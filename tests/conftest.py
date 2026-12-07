import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # repository root: import abqhist
sys.path.insert(0, HERE)                   # tests/: import fake_odb
