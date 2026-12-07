# -*- coding: utf-8 -*-
"""Export ALL history output of Abaqus .odb files to the results store.

Runs in Abaqus Python (2.7 in Abaqus 2019, 3.x in Abaqus 2024+). Use the same
Abaqus version that wrote the .odb:

    abaqus python abqhist/extract.py jobs/Cantilever-Static.odb
    abaqus python abqhist/extract.py jobs/*.odb
    abaqus python abqhist/extract.py my.odb --out C:/somewhere/results

Every history point gets a `set` name: the smallest node/element set that
contains it (e.g. TIP, GAUGE), or MODEL for whole-model output such as
energies. Curves can then be chosen by name instead of node/element numbers.
"""
from __future__ import print_function

import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from abqhist import store  # noqa: E402  (stdlib only, safe in Abaqus Python)

#: Sets larger than this are never used to name a history point.
MAX_SET_SIZE = 20000


def history_records(odb):
    """Yield one record per history value in an open odb.

    Record = (step, region, set, label, ip, variable, step_time, total_time, value),
    i.e. store.COLUMNS without 'job'. `odb` is anything shaped like an
    odbAccess Odb (the tests use a small fake).
    """
    node_sets = _set_index(odb, 'nodeSets', 'nodes')
    elem_sets = _set_index(odb, 'elementSets', 'elements')
    for step_name, step in odb.steps.items():
        t0 = step.totalTime
        for region_name, region in step.historyRegions.items():
            set_name, label, ip = _point(region.point, node_sets, elem_sets)
            for var, output in region.historyOutputs.items():
                for t, v in output.data:
                    yield (step_name, region_name, set_name, label, ip, var,
                           float(t), float(t0 + t), float(v))


def odb_meta(odb):
    """Procedure, steps and material properties of an open odb."""
    steps = [{'name': name, 'procedure': s.procedure,
              'total_time_start': s.totalTime, 'time_period': s.timePeriod}
             for name, s in odb.steps.items()]
    return {'procedure': steps[0]['procedure'] if steps else '',
            'steps': steps, 'materials': _materials(odb)}


def export(odb_path, results=None):
    """Open an .odb read-only and store all its history output. Returns the CSV path."""
    from odbAccess import openOdb  # only available inside Abaqus Python
    job = os.path.splitext(os.path.basename(odb_path))[0]
    odb = openOdb(os.path.abspath(odb_path), readOnly=True)
    try:
        csv_file = store.write(job, history_records(odb), odb_meta(odb), results)
    finally:
        odb.close()
    print('[abqhist] %s -> %s' % (job, csv_file))
    return csv_file


# ------------------------------------------------------------------ helpers --
def _set_index(odb, kind, member):
    """{(instance, label): name of the smallest set containing it}.

    Part/instance sets are considered before assembly sets, so on a tie the
    set you defined on the part wins. Sets Abaqus makes itself are skipped.
    """
    best = {}

    def add(name, members):
        n = len(members)
        if _generated(name) or n == 0 or n > MAX_SET_SIZE:
            return
        for m in members:
            key = (m.instanceName, m.label)
            if key not in best or n < best[key][0]:
                best[key] = (n, name)

    assembly = odb.rootAssembly
    for inst in assembly.instances.values():
        for name, s in getattr(inst, kind).items():
            add(name, getattr(s, member, None) or ())
    for name, s in getattr(assembly, kind).items():
        for group in getattr(s, member, None) or ():  # one sequence per instance
            add(name, group)
    return dict((k, v[1]) for k, v in best.items())


def _generated(name):
    """Sets Abaqus creates itself: ' ALL NODES', 'REFERENCE_POINT_FLOOR-1    1',
    diagnostic sets such as 'WarnNodeBcIntersectKinCon' / 'ErrElemExcessDistortion'."""
    return (len(name.split()) != 1 or name.startswith(('Warn', 'Err', '_'))
            or name.upper().startswith('REFERENCE_POINT_'))


def _point(point, node_sets, elem_sets):
    """(set name, label, integration point) of a history point."""
    element = _member(point, 'element')
    if element is not None:
        ip = _member(point, 'ipNumber') or ''
        return elem_sets.get((element.instanceName, element.label), ''), element.label, ip
    node = _member(point, 'node')
    if node is not None:
        return node_sets.get((node.instanceName, node.label), ''), node.label, ''
    return store.MODEL, '', ''


def _member(obj, name):
    """obj.name, or None. odbAccess may raise (not only AttributeError) for
    members that do not apply, e.g. point.element on a node history point."""
    try:
        return getattr(obj, name)
    except Exception:
        return None


def _materials(odb):
    """{material: {'E', 'nu', 'rho', 'alpha'}} for the properties that exist."""
    props = {}
    for name, mat in odb.materials.items():
        p = {}
        for attr, keys in (('elastic', ('E', 'nu')), ('density', ('rho',)),
                           ('expansion', ('alpha',))):
            try:
                p.update(zip(keys, getattr(mat, attr).table[0]))
            except Exception:  # property not defined for this material
                pass
        props[name] = p
    return props


def main(argv):
    results, paths = None, []
    args = iter(argv)
    for a in args:
        if a in ('--out', '-o'):
            results = next(args)
        elif not a.startswith('-'):
            paths.extend(glob.glob(a) or [a])
    if not paths:
        print(__doc__)
        return 1
    for p in paths:
        export(p, results)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
