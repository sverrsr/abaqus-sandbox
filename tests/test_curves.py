"""load / select / wide / plot on a small results folder written through the store."""
import matplotlib
import pytest

matplotlib.use('Agg')

import abqhist as ah  # noqa: E402
from abqhist import store  # noqa: E402


def write_job(folder, job, E, amplitude):
    recs = []
    for t in (0.0, 0.5, 1.0):
        recs.append(('Load', 'Node BEAM-1.3', 'TIP', 3, '', 'U2', t, t, -amplitude * t))
        recs.append(('Load', 'Element BEAM-1.7 Int Point 1', 'GAUGE', 7, 1, 'MISES', t, t, 47.0 * t))
        recs.append(('Load', 'Assembly ASSEMBLY', 'MODEL', '', '', 'ALLKE', t, t, 1.0))
    store.write(job, recs, {'procedure': '*DYNAMIC, EXPLICIT',
                            'materials': {'STEEL': {'E': E, 'nu': 0.3}}}, folder)


@pytest.fixture
def results(tmp_path):
    write_job(tmp_path, 'Run-E210', 210000.0, 0.2)
    write_job(tmp_path, 'Run-E70', 70000.0, 0.6)
    return tmp_path


def test_load_adds_procedure_and_material_columns(results):
    df = ah.load(results=results)
    assert set(df['job']) == {'Run-E210', 'Run-E70'}
    assert df.groupby('job')['E'].first().to_dict() == {'Run-E210': 210000.0, 'Run-E70': 70000.0}
    assert set(df['procedure']) == {'Dynamic, Explicit'}


def test_jobs_table(results):
    assert list(ah.jobs(results).index) == ['Run-E210', 'Run-E70']


def test_select_by_set_name_case_insensitive(results):
    df = ah.load(results=results)
    assert len(ah.select(df, 'U2', 'tip')) == 6


def test_select_falls_back_to_region_text(results):
    df = ah.load(results=results)
    d = ah.select(df, 'MISES', 'BEAM-1.7', jobs='Run-E70')
    assert list(d['value']) == [0.0, 23.5, 47.0]


def test_wide_is_time_by_curve(results):
    w = ah.wide(ah.load('Run-E70', results=results))
    assert w.shape == (3, 3)
    assert w[('TIP', 'Node BEAM-1.3', 'U2')].iloc[-1] == pytest.approx(-0.6)


def test_wide_needs_a_job_when_several(results):
    with pytest.raises(ValueError):
        ah.wide(ah.load(results=results))


def test_plot_one_curve_per_job_with_formatted_labels(results):
    ax = ah.plot(ah.load(results=results), 'U2', where='TIP', label='E = {E:g}')
    assert sorted(t.get_text() for t in ax.get_legend().get_texts()) == ['E = 210000', 'E = 70000']
    assert len(ax.lines) == 2


def test_plot_explains_missing_data(results):
    with pytest.raises(ValueError, match='variables'):
        ah.plot(ah.load(results=results), 'S11', where='TIP')


def test_plot_scales_time_and_values(results):
    ax = ah.plot(ah.load('Run-E70', results=results), 'U2', where='TIP', xscale=1e3, scale=10)
    x, y = ax.lines[0].get_data()
    assert list(x) == [0.0, 500.0, 1000.0]
    assert y[-1] == pytest.approx(-6.0)
