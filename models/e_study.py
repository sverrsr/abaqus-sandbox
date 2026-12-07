# -*- coding: utf-8 -*-
"""Example 2 - Parameter study: the explicit cantilever for several E-moduli.

This is the workflow for "many analyses with different E": one function
builds a model from parameters, a loop makes one job per value, and every
job is exported when it finishes. The notebook then reads E from the
results, so nothing has to be bookkept by hand.

In Abaqus/CAE:  File > Run Script... > models/e_study.py
From a terminal in the repository root:
    abaqus cae noGUI=models/e_study.py -- --run

Change E_VALUES (or the name pattern) and run again; new jobs are added to
results/ next to the old ones.
"""
from abaqus import *
from abaqusConstants import *

import inspect
import os
import sys

HERE = os.path.dirname(os.path.abspath(inspect.getfile(inspect.currentframe())))
sys.path.insert(0, HERE)
import cantilever  # noqa: E402  (models/cantilever.py: build() and main())
try:
    from importlib import reload  # Python 3 (Abaqus 2024+)
except ImportError:
    pass                          # Python 2 (Abaqus 2019): reload is a builtin
cantilever = reload(cantilever)   # pick up edits when re-run in the same CAE session

E_VALUES = [70000.0, 140000.0, 210000.0]   # MPa: aluminium ... steel

CASES = [('EStudy-E%03d' % (E / 1000), 'explicit', E) for E in E_VALUES]

if __name__ == '__main__':
    cantilever.main(sys.argv, cases=CASES, cae_file='e_study.cae')
