"""Load and plot exported history output (ordinary Python 3, pandas + matplotlib).

    import abqhist as ah
    df = ah.load()                              # every exported job
    ah.variables(df)                            # what is available
    ah.plot(df, 'U2', where='TIP')              # all jobs on top of each other
    ah.plot(df, 'U2', where='TIP', label='E = {E:g}')
    ah.wide(df, 'Cantilever-Explicit')          # time x (set, region, variable)
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

from . import store


def jobs(results=None) -> pd.DataFrame:
    """One row per exported job: procedure and material properties."""
    rows = [{'job': j, **store.job_info(store.read_meta(j, results))}
            for j in store.jobs(results)]
    return pd.DataFrame(rows).set_index('job') if rows else pd.DataFrame()


def load(jobs=None, results=None) -> pd.DataFrame:
    """Read one job (str), several (list) or all (None) into one long DataFrame.

    Columns: store.COLUMNS plus the job's procedure and material properties
    (E, nu, rho, ...), so those can be used for filtering and in labels.
    """
    names = store.jobs(results) if jobs is None else [jobs] if isinstance(jobs, str) else list(jobs)
    if not names:
        raise FileNotFoundError(f'No exported jobs in {store.results_dir(results)}')
    frames = []
    for job in names:
        d = pd.read_csv(store.history_path(job, results),
                        dtype={'set': str, 'region': str, 'variable': str, 'step': str})
        d['set'] = d['set'].fillna('')
        for k, v in store.job_info(store.read_meta(job, results)).items():
            d[k] = v
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def variables(df) -> pd.DataFrame:
    """Which variables exist in which set/region, and how many points (all jobs)."""
    return (df.groupby(['set', 'region', 'variable']).size()
              .rename('points').reset_index())


def select(df, variable=None, where=None, jobs=None) -> pd.DataFrame:
    """Rows for one variable, set/region and job(s); None means all.

    where: a set name, case-insensitive ('TIP', 'MODEL'), or else any part of
           the region name ('Node BEAM-1.729').
    """
    d = df
    if variable is not None:
        d = d[d['variable'] == variable]
    if where is not None:
        by_set = d['set'].str.upper() == where.upper()
        d = d[by_set] if by_set.any() else d[d['region'].str.contains(where, case=False, regex=False)]
    if jobs is not None:
        d = d[d['job'].isin([jobs] if isinstance(jobs, str) else jobs)]
    return d


def wide(df, job=None, x='total_time') -> pd.DataFrame:
    """One job as a matrix: rows = time, columns = (set, region, variable)."""
    if job is not None:
        df = df[df['job'] == job]
    elif df['job'].nunique() > 1:
        raise ValueError('Several jobs in df: choose one with job=...')
    return df.pivot_table(index=x, columns=['set', 'region', 'variable'], values='value')


def plot(df, variable, where=None, jobs=None, x='total_time', label=None,
         ax=None, scale=1.0, xscale=1.0, **plot_kw):
    """Plot a history variable against time, one curve per job and region, overlaid.

    variable : 'U2', 'MISES', 'ALLKE', ...
    where    : set name ('TIP', 'GAUGE', 'MODEL') or part of the region name
    jobs     : job name or list (None = all in df)
    x        : 'total_time' or 'step_time'
    label    : format string over any column, e.g. '{job}', '{procedure}', 'E = {E:g}'.
               Default '{job}', plus the region when a job has several.
    scale    : factor applied to the values (e.g. 1e-3 for N -> kN)
    xscale   : factor applied to time (e.g. 1e3 for ms, 1e6 for microseconds)
    plot_kw  : passed to matplotlib (color, ls, lw, ...)
    Returns the matplotlib axis, so you can add to or restyle the plot.
    """
    d = select(df, variable, where, jobs)
    if d.empty:
        raise ValueError(f'No data for variable={variable!r}, where={where!r}, jobs={jobs!r}. '
                         'See variables(df).')
    if label is None:
        several = d.groupby('job')['region'].nunique().max() > 1
        label = '{job}' + (' {region}' if several else '')
    if ax is None:
        _, ax = plt.subplots(figsize=(8, 4.5))
    for _, g in d.groupby(['job', 'region'], sort=False):
        g = g.sort_values(x)
        ax.plot(g[x] * xscale, g['value'] * scale, label=label.format(**g.iloc[0].to_dict()), **plot_kw)
    ax.set_xlabel('Total time' if x == 'total_time' else 'Step time')
    ax.set_ylabel(variable if where is None else f'{variable} @ {where}')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize='small')
    return ax
