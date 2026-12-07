"""The results store: what extract writes is what curves reads."""
import csv

from abqhist import store

RECORDS = [('Load', 'Node BEAM-1.3', 'TIP', 3, '', 'U2', 0.0, 0.0, 0.0),
           ('Load', 'Node BEAM-1.3', 'TIP', 3, '', 'U2', 1.0, 1.0, -0.19178123456789)]
META = {'procedure': '*DYNAMIC, EXPLICIT', 'steps': [],
        'materials': {'STEEL': {'E': 210000.0, 'nu': 0.3}}}


def test_write_then_read(tmp_path):
    path = store.write('Job-A', iter(RECORDS), META, tmp_path)
    with open(path, newline='') as f:
        rows = list(csv.reader(f))
    assert tuple(rows[0]) == store.COLUMNS
    assert rows[2][0] == 'Job-A'
    assert float(rows[2][-1]) == -0.19178123456789  # full float precision
    assert store.read_meta('Job-A', tmp_path)['materials'] == META['materials']
    assert store.jobs(tmp_path) == ['Job-A']


def test_jobs_are_sorted_and_missing_meta_is_empty(tmp_path):
    for j in ('B', 'A'):
        store.write(j, [], {}, tmp_path)
    assert store.jobs(tmp_path) == ['A', 'B']
    assert store.read_meta('nope', tmp_path) == {}


def test_results_folder_from_environment(tmp_path, monkeypatch):
    monkeypatch.setenv('ABQHIST_RESULTS', str(tmp_path))
    store.write('Env-Job', [], {})
    assert store.jobs() == ['Env-Job']


def test_job_info_one_material():
    assert store.job_info(META) == {'procedure': 'Dynamic, Explicit', 'E': 210000.0, 'nu': 0.3}


def test_job_info_several_materials_are_prefixed():
    meta = {'procedure': '*STATIC',
            'materials': {'STEEL': {'E': 210000.0}, 'ALU': {'E': 70000.0}}}
    assert store.job_info(meta) == {'procedure': 'Static', 'STEEL.E': 210000.0, 'ALU.E': 70000.0}
