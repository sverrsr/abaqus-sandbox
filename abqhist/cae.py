# -*- coding: utf-8 -*-
"""Helpers for Abaqus/CAE model scripts (run inside Abaqus/CAE, 2019 or 2024+).

    import os, sys, inspect
    HERE = os.path.dirname(os.path.abspath(inspect.getfile(inspect.currentframe())))
    sys.path.insert(0, os.path.dirname(HERE))      # repository root
    from abqhist import cae

    cae.request_history(model, 'Load', {
        'TIP':   ('U2', 'V2'),                     # node set
        'GAUGE': ('S11', 'MISES'),                 # element set
        'MODEL': ('ALLKE', 'ALLSE'),               # whole model
    }, points=500)
    cae.use_job_folder()                           # jobs run in jobs/ -> auto export
    cae.run(jobs)                                  # submit and wait

The convention that makes exported curves easy to plot: history output only
on *named* sets, a fixed number of points per curve in Explicit, and the
default request H-Output-1 removed.
"""
from __future__ import print_function

import os

from abaqusConstants import FINITE, KINEMATIC, OFF

from abqhist import store

JOBS = os.path.join(store.REPO, 'jobs')


def request_history(model, step, outputs, points=1000):
    """Replace all history requests of `model` with one request per set.

    model   : mdb.models[...]
    step    : name of the step to create the requests in
    outputs : {set name: (variables...)}; set name 'MODEL' = whole model.
              Sets are looked up in the assembly, then in each instance.
    points  : Explicit: evenly spaced points per curve.
              Standard: ignored, every increment is written.
    """
    for name in list(model.historyOutputRequests.keys()):
        del model.historyOutputRequests[name]
    explicit = 'Explicit' in type(model.steps[step]).__name__
    freq = {'numIntervals': points} if explicit else {'frequency': 1}
    for set_name, variables in outputs.items():
        kw = dict(freq)
        if set_name != store.MODEL:
            kw['region'] = _find_set(model, set_name)
        model.HistoryOutputRequest(name=set_name, createStepName=step,
                                   variables=tuple(variables), **kw)


def contact_pair(model, name, main, secondary, prop, step='Initial'):
    """Abaqus/Explicit surface-to-surface contact pair.

    Abaqus 2022+ calls the surfaces main/secondary; older versions use
    master/slave. This works with both.
    """
    kw = dict(name=name, createStepName=step, interactionProperty=prop,
              mechanicalConstraint=KINEMATIC, sliding=FINITE)
    try:
        return model.SurfaceToSurfaceContactExp(main=main, secondary=secondary, **kw)
    except TypeError:
        return model.SurfaceToSurfaceContactExp(master=main, slave=secondary, **kw)


def use_job_folder():
    """Run jobs in jobs/, where abaqus_v6.env exports each finished job."""
    if not os.path.isdir(JOBS):
        os.makedirs(JOBS)
    os.chdir(JOBS)
    return JOBS


def run(jobs):
    """Submit jobs one after another and wait for each to finish."""
    for job in jobs:
        print('[abqhist] running %s ...' % job.name)
        job.submit(consistencyChecking=OFF)
        job.waitForCompletion()


def write_inputs(jobs):
    for job in jobs:
        job.writeInput(consistencyChecking=OFF)


def _find_set(model, name):
    a = model.rootAssembly
    if name in a.sets.keys():
        return a.sets[name]
    for inst in a.instances.values():
        if name in inst.sets.keys():
            return inst.sets[name]
    available = sorted(set(a.sets.keys()).union(
        *[inst.sets.keys() for inst in a.instances.values()]))
    raise KeyError('Set %r not found in model %r. Available: %s'
                   % (name, model.name, ', '.join(available)))


__all__ = ['request_history', 'contact_pair', 'use_job_folder', 'run',
           'write_inputs', 'JOBS']
