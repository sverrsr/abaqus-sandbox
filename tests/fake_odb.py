"""A tiny stand-in for an odbAccess Odb, shaped like the parts extract.py reads.

    odb = fake_odb(
        steps={'Load': step(history={...})},
        instance_sets={'BEAM-1': {'TIP': [3]}},
        assembly_sets={'BOTH': {'BEAM-1': [3, 4]}},
    )
"""
from types import SimpleNamespace as NS


def member(instance, label):
    return NS(instanceName=instance, label=label)


def node_point(instance, label):
    return NS(node=member(instance, label), element=None)


def element_point(instance, label, ip=1):
    return NS(element=member(instance, label), node=None, ipNumber=ip)


def model_point():
    return NS(node=None, element=None)


def region(point, **outputs):
    """outputs: variable=[(t, value), ...]"""
    return NS(point=point, historyOutputs={k: NS(data=v) for k, v in outputs.items()})


def step(history, total_time=0.0, time_period=1.0, procedure='*STATIC'):
    return NS(historyRegions=history, totalTime=total_time,
              timePeriod=time_period, procedure=procedure)


def fake_odb(steps, instance_nodes=None, instance_elems=None, assembly_nodes=None,
             assembly_elems=None, materials=None):
    """*_nodes/*_elems: instance sets {inst: {set: [labels]}},
    assembly sets {set: {inst: [labels]}}."""
    instance_nodes, instance_elems = instance_nodes or {}, instance_elems or {}
    names = set(instance_nodes) | set(instance_elems)
    instances = {
        i: NS(nodeSets={s: NS(nodes=[member(i, l) for l in ls])
                        for s, ls in instance_nodes.get(i, {}).items()},
              elementSets={s: NS(elements=[member(i, l) for l in ls])
                           for s, ls in instance_elems.get(i, {}).items()})
        for i in names}

    def assembly_sets(spec, attr):
        return {s: NS(**{attr: [[member(i, l) for l in ls] for i, ls in per_inst.items()]})
                for s, per_inst in (spec or {}).items()}

    return NS(
        steps=steps,
        rootAssembly=NS(instances=instances,
                        nodeSets=assembly_sets(assembly_nodes, 'nodes'),
                        elementSets=assembly_sets(assembly_elems, 'elements')),
        materials=materials or {},
    )
