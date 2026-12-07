"""abqhist: Abaqus history output -> pandas -> plots.

    import abqhist as ah
    df = ah.load()
    ah.plot(df, 'U2', where='TIP')

Modules
    store    on-disk format of exported results (stdlib, Python 2.7 and 3)
    extract  .odb -> store; runs in Abaqus Python
    cae      helpers for Abaqus/CAE model scripts; runs in Abaqus/CAE
    curves   store -> pandas -> matplotlib; ordinary Python 3

The plotting functions are imported lazily, so `from abqhist import store`
also works inside Abaqus Python, where pandas is not installed.
"""
__version__ = '0.2.0'

_PLOT = ('load', 'jobs', 'variables', 'select', 'wide', 'plot')
__all__ = list(_PLOT)


def __getattr__(name):  # Python 3.7+: import pandas/matplotlib only when needed
    if name in _PLOT:
        import importlib
        return getattr(importlib.import_module(__name__ + '.curves'), name)
    raise AttributeError('module %r has no attribute %r' % (__name__, name))
