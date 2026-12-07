# -*- coding: utf-8 -*-
"""The results store: how exported history output is laid out on disk.

This is the only module that knows the file format. Both sides use it:
  * abqhist/extract.py writes through it, inside Abaqus Python
    (2.7 in Abaqus 2019, 3.x in Abaqus 2024+);
  * abqhist/curves.py reads through it, in ordinary Python 3.
It therefore uses only the standard library and runs on Python 2.7 and 3.x.

Layout, one pair of files per job:
    <results>/<job>_history.csv   one row per (history point, time)
    <results>/<job>_meta.json     procedure, steps, material properties

<results> is `results/` in the repository root unless the environment
variable ABQHIST_RESULTS or an explicit `results` argument says otherwise.
"""
from __future__ import print_function

import csv
import glob
import io
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: Columns of <job>_history.csv, in order.
COLUMNS = ('job', 'step', 'region', 'set', 'label', 'ip', 'variable',
           'step_time', 'total_time', 'value')

#: Set name used for whole-model history output (energies etc.).
MODEL = 'MODEL'

_HISTORY = '_history.csv'
_META = '_meta.json'


def results_dir(results=None):
    """The results folder: `results`, else $ABQHIST_RESULTS, else <repo>/results."""
    return os.path.abspath(results or os.environ.get('ABQHIST_RESULTS')
                           or os.path.join(REPO, 'results'))


def history_path(job, results=None):
    return os.path.join(results_dir(results), job + _HISTORY)


def meta_path(job, results=None):
    return os.path.join(results_dir(results), job + _META)


def jobs(results=None):
    """Names of all exported jobs, sorted."""
    files = glob.glob(os.path.join(results_dir(results), '*' + _HISTORY))
    return sorted(os.path.basename(f)[:-len(_HISTORY)] for f in files)


def write(job, records, meta, results=None):
    """Store one job. Returns the CSV path.

    records: iterable of tuples matching COLUMNS without 'job':
             (step, region, set, label, ip, variable, step_time, total_time, value)
    meta:    dict with 'procedure', 'steps', 'materials' (see extract.py)
    """
    folder = results_dir(results)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    csv_file = history_path(job, folder)
    if sys.version_info[0] == 2:
        f = open(csv_file, 'wb')
    else:
        f = open(csv_file, 'w', newline='')
    with f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for r in records:
            w.writerow((job,) + tuple(_cell(x) for x in r))
    meta = dict(meta, job=job)
    with io.open(meta_path(job, folder), 'w', encoding='utf-8') as f:
        f.write(_text(json.dumps(meta, indent=2, sort_keys=True)))
    return csv_file


def read_meta(job, results=None):
    """The meta dict of a job, or {} if it has none."""
    p = meta_path(job, results)
    if not os.path.exists(p):
        return {}
    with io.open(p, encoding='utf-8') as f:
        return json.load(f)


def job_info(meta):
    """Flatten meta into the per-job columns used for labels and filtering.

    {'procedure': 'Dynamic, Explicit', 'E': 210000.0, 'nu': 0.3, ...}
    Material properties are prefixed with the material name when the model
    has more than one material ('STEEL.E', 'RUBBER.E').
    """
    info = {'procedure': meta.get('procedure', '').lstrip('*').title()}
    mats = meta.get('materials', {})
    for name, props in mats.items():
        for k, v in props.items():
            info[k if len(mats) == 1 else name + '.' + k] = v
    return info


def _cell(x):
    """Floats with full precision, everything else as text."""
    return repr(x) if isinstance(x, float) else x


def _text(s):
    return s.decode('utf-8') if isinstance(s, bytes) else s
