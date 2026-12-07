"""extract.py through its interface, with a fake odb instead of Abaqus."""
from types import SimpleNamespace as NS

from abqhist import extract, store
from fake_odb import (element_point, fake_odb, model_point, node_point,
                      region, step)


def records(odb):
    return list(extract.history_records(odb))


def by_variable(recs):
    return {r[5]: r for r in recs}


def test_history_point_is_named_by_its_set():
    odb = fake_odb(
        steps={'Load': step({
            'Node BEAM-1.3': region(node_point('BEAM-1', 3), U2=[(0.0, 0.0), (1.0, -0.2)]),
            'Element BEAM-1.7 Int Point 1': region(element_point('BEAM-1', 7), MISES=[(1.0, 47.0)]),
            'Assembly ASSEMBLY': region(model_point(), ALLSE=[(1.0, 9.5)]),
        })},
        instance_nodes={'BEAM-1': {'TIP': [3], 'ALL': [1, 2, 3, 4]}},
        instance_elems={'BEAM-1': {'GAUGE': [7], 'ALL': [5, 6, 7]}},
    )
    recs = records(odb)
    names = {(r[5], r[2]) for r in recs}
    assert names == {('U2', 'TIP'), ('MISES', 'GAUGE'), ('ALLSE', store.MODEL)}
    mises = by_variable(recs)['MISES']
    assert mises[3:5] == (7, 1)  # element label, integration point


def test_record_layout_matches_store_columns():
    odb = fake_odb(steps={'Load': step({'Node BEAM-1.3': region(node_point('BEAM-1', 3), U2=[(0.5, -0.1)])},
                                       total_time=2.0)},
                   instance_nodes={'BEAM-1': {'TIP': [3]}})
    (r,) = records(odb)
    assert len(r) == len(store.COLUMNS) - 1  # all columns except 'job'
    assert r == ('Load', 'Node BEAM-1.3', 'TIP', 3, '', 'U2', 0.5, 2.5, -0.1)


def test_smallest_set_wins_and_part_sets_win_ties():
    odb = fake_odb(
        steps={'S': step({'n': region(node_point('CYL-1', 1), U2=[(0.0, 0.0)])})},
        instance_nodes={'CYL-1': {'BOTTOM': [1], 'BASE': [1, 2, 3]}},
        assembly_nodes={'PAIR': {'CYL-1': [1]}, 'BIG': {'CYL-1': [1, 2, 3, 4, 5]}},
    )
    assert records(odb)[0][2] == 'BOTTOM'


def test_sets_abaqus_generates_are_ignored():
    odb = fake_odb(
        steps={'S': step({'n': region(node_point('FLOOR-1', 1), RF2=[(0.0, 0.0)])})},
        instance_nodes={'FLOOR-1': {'FLOOR_RP': [1, 2]}},  # larger, but user-defined
        assembly_nodes={'WarnNodeBcIntersectKinCon': {'FLOOR-1': [1]},
                        'REFERENCE_POINT_FLOOR-1        1': {'FLOOR-1': [1]},
                        ' ALL NODES': {'FLOOR-1': [1]}},
    )
    assert records(odb)[0][2] == 'FLOOR_RP'


def test_point_outside_any_set_gets_empty_set_name():
    odb = fake_odb(steps={'S': step({'n': region(node_point('B-1', 9), U1=[(0.0, 1.0)])})})
    assert records(odb)[0][2] == ''


def test_meta_reads_procedure_and_only_defined_properties():
    class Missing:
        @property
        def table(self):
            raise RuntimeError('not defined')  # odbAccess raises for absent properties

    steel = NS(elastic=NS(table=((210000.0, 0.3),)), density=NS(table=((7.85e-9,),)),
               expansion=Missing())
    odb = fake_odb(steps={'Impact': step({}, procedure='*DYNAMIC, EXPLICIT', time_period=6e-5)},
                   materials={'STEEL': steel})
    meta = extract.odb_meta(odb)
    assert meta['procedure'] == '*DYNAMIC, EXPLICIT'
    assert meta['materials'] == {'STEEL': {'E': 210000.0, 'nu': 0.3, 'rho': 7.85e-9}}
    assert meta['steps'][0]['time_period'] == 6e-5
