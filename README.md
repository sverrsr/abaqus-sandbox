# abqhist

**Abaqus history output → pandas → plots, automatically after every job.**

Abaqus/CAE's XY plotting is built for clicking. When you run many analyses (parameter studies, Standard vs Explicit, ...), you want every history curve of every job as a table you can filter and overlay. `abqhist` does that:

- **Any `.odb`.** One command exports all history output of jobs you have already run, wherever they are. Jobs run in this repository's `jobs/` folder are exported automatically.
- **Curves by name.** Each curve is named after the set it was requested on (`TIP`, `GAUGE`, `FLOOR_RP`), with no node or element numbers.
- **No bookkeeping.** E, ν, ρ, α and the procedure are read from the `.odb`, so labels like `E = 70000 MPa` come for free.

```python
import abqhist as ah

df = ah.load()                                          # every exported job
ah.plot(df, 'U2', where='TIP', label='E = {E:g} MPa')   # all jobs overlaid
```

![E-modulus study](docs/e_study.png)
![Drop test](docs/drop_test.png)

## Get started with your own jobs

You have jobs that are already run, in your own CAE work directory. This is how to plot their history output.

**`abqhist` does not read `.odb` files from Python 3.** Only Abaqus's own Python can open an `.odb`. So there are two steps:

1. **Export** (once per job, Abaqus Python): `.odb` → `<job>_history.csv` + `<job>_meta.json`
2. **Load and plot** (any time, Python 3): CSV → pandas → matplotlib

### 0. Folders

The repository, your CAE files and your notebook can each be anywhere, and no folder needs a special name. The only rule: the export (`--out`) and the notebook (`ABQHIST_RESULTS`) must point to the **same results folder**. For example:

```
C:\tools\abaqus-sandbox\       this repository (download as zip, unpack anywhere)
E:\project\
    analysis.ipynb             your notebook
    cae\                       CAE work directory: Job-1.odb, Job-2.odb, ...
    results\                   created by step 1: Job-1_history.csv, Job-1_meta.json, ...
```

Python 3 needs `pandas` and `matplotlib` (`pip install pandas matplotlib`).

### 1. Export the `.odb` files

In a terminal (cmd or PowerShell), from any folder:

```bat
abaqus python C:\tools\abaqus-sandbox\abqhist\extract.py E:\project\cae\*.odb --out E:\project\results
```

It prints `[abqhist] Job-1 -> ...\Job-1_history.csv` for each job.

- **Use the Abaqus version that ran the job.** An `.odb` can't be read by an older Abaqus. If you have several versions installed, the command may be `abq2019`, `abq2024`, ... instead of `abaqus`.
- **This can be slow for dense output.** Export time and file size follow the number of history points. An Explicit job with output at every increment can have 1 million points: roughly 15 minutes and 90 MB of CSV. You only export once, and loading the CSV afterwards takes seconds. See [Requesting history output](#requesting-history-output) to keep new jobs small.
- Export one job at a time by giving its file name instead of `*.odb`. Exporting a job again overwrites its CSV.

### 2. Load and plot in a notebook

The first cell of `E:\project\analysis.ipynb`:

```python
import os, sys
sys.path.insert(0, r'C:\tools\abaqus-sandbox')              # where the repository is
os.environ['ABQHIST_RESULTS'] = r'E:\project\results'       # where step 1 wrote the CSV files

import abqhist as ah
```

Use **absolute paths**. A relative path is resolved from the notebook's working directory, which in VS Code is not always the notebook's folder. Set `ABQHIST_RESULTS` before the first `ah.` call. Without it, `abqhist` looks in `results\` inside the repository.

Then:

```python
ah.jobs()                          # table of exported jobs (job names are the index)
ah.jobs().index.tolist()           # just the names: ['Job-1', 'Job-2']

df = ah.load()                     # all jobs, or ah.load(['Job-1', 'Job-2'])
ah.variables(df)                   # which sets and variables exist
ah.plot(df, 'U2', where='TIP')     # one curve per job, overlaid
```

Job names are the file names without `_history.csv`. They are case-sensitive: `Job-1` is not `job1`.

### Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `ModuleNotFoundError: No module named 'abqhist'` | The `sys.path.insert` path must be the repository folder, the one that **contains** `abqhist\`, not `abqhist\` itself. `'..'` only works for the notebooks inside this repository. Alternatively run `pip install -e C:\tools\abaqus-sandbox` once, and no `sys.path` line is needed. |
| `ah.jobs()` is empty, or `No exported jobs in ...` | No `*_history.csv` in the folder `abqhist` looks in. Check it with `from abqhist import store; store.results_dir()`. Then check that step 1 ran, and that `--out` and `ABQHIST_RESULTS` are the same folder. |
| `None of [Index([...])] are in the [index]` or `KeyError` with a job name | The name doesn't match an exported job. Copy the names from `ah.jobs().index.tolist()`. |
| `ah.jobs()['job']` gives `KeyError: 'job'` | The job names are the index: `ah.jobs().index`. In a loaded `df`, `job` *is* a column: `df['job'].unique()`. |
| `No data for variable=...` from `plot` | That variable/set combination doesn't exist. See `ah.variables(df)`. |
| Export takes very long, CSV is huge | Too many history points. See [Requesting history output](#requesting-history-output). |
| `.odb` can't be opened during export | Wrong Abaqus version: use the one that ran the job. |

## How it works

```mermaid
flowchart LR
  subgraph CAE["Abaqus/CAE (2019: Python 2.7 · 2024+: Python 3)"]
    M["models/*.py<br/>or your own model"] -- "abqhist.cae<br/>request_history()" --> J["job runs in jobs/"]
  end
  J -- "jobs/abaqus_v6.env<br/>onJobCompletion" --> X["abqhist/extract.py<br/>(same Abaqus version)"]
  X -- "abqhist/store.py" --> R[("results/<br/>&lt;job&gt;_history.csv<br/>&lt;job&gt;_meta.json")]
  R -- "abqhist/store.py" --> C["abqhist/curves.py<br/>load · select · wide · plot"]
  C --> N["notebooks/*.ipynb"]
```

| Module | Runs in | Job |
|---|---|---|
| [`abqhist/store.py`](abqhist/store.py) | both (stdlib only) | The on-disk format: folder, file names, columns, meta. The only place that knows it. |
| [`abqhist/extract.py`](abqhist/extract.py) | Abaqus Python | `.odb` → store. Names every history point after its smallest set. |
| [`abqhist/curves.py`](abqhist/curves.py) | Python 3 + pandas | store → DataFrame → matplotlib. |
| [`abqhist/cae.py`](abqhist/cae.py) | Abaqus/CAE | Helpers for model scripts: history requests by set name, contact pairs, running jobs. |
| [`jobs/abaqus_v6.env`](jobs/abaqus_v6.env) | Abaqus | Completion hook: exports each job run in `jobs/`. |

## Run the examples

Requires Abaqus (tested with 2019; written for 2024+ as well, see below) and Python 3 with pandas and matplotlib.

```bash
pip install -e .                                   # the Python 3 side
abaqus cae noGUI=models/cantilever.py -- --run     # example 1: 3 jobs
abaqus cae noGUI=models/e_study.py -- --run        # example 2: 3 jobs
abaqus cae noGUI=models/drop_test.py -- --run      # example 3: 2 jobs
```

Then open the notebooks in order:

| Notebook | Shows |
|---|---|
| [01_quickstart](notebooks/01_quickstart.ipynb) | `jobs`, `load`, `variables`, `plot`, `select`, `wide` on one job |
| [02_compare_procedures](notebooks/02_compare_procedures.ipynb) | Static vs implicit vs explicit, reference lines, energy balance |
| [03_parameter_study](notebooks/03_parameter_study.ipynb) | Curves labelled by E, summary table per job, peak vs E |
| [04_drop_test](notebooks/04_drop_test.ipynb) | Different model and sets, contact force, units with `scale`/`xscale` |

**In Abaqus/CAE:** *File → Run Script… → `models/cantilever.py`* (or `e_study.py`, `drop_test.py`) builds the models in your session, like replaying an `.rpy` file, and sets the work directory to `jobs/`. Submit from the Job Manager. Each job is exported when it finishes.

## Requesting history output

What you request in CAE decides what you can plot, and how long the export takes.

1. **Name the sets** you want curves for (Part or Assembly module), e.g. `TIP`, `CENTER`. The set name becomes the curve name. Points that are in no named set get an empty set name, and you pick them by region instead (`where='Node PART-1.729'`).
2. **Request history output on those sets only.** Every node or element in the set becomes its own curve, so a set of 500 nodes × 3 variables is 1500 curves. Requests without a region (energies) become `MODEL`.
3. **In Explicit, use *Frequency: Evenly spaced time intervals*** (e.g. 1000 points). Output at every increment, or every *n*th, can mean tens of thousands of points per curve, a CSV of hundreds of MB and an export that takes many minutes.
4. **Export the job:** by hand as in [step 1](#1-export-the-odb-files), or automatically by running it with this repository's `jobs/` as the work directory (*File → Set Work Directory*). The automatic export writes to `results/` in the repository, and only works for jobs run in `jobs/`, because that is where its `abaqus_v6.env` is.

In a model script, steps 1 and 2 are one call:

```python
from abqhist import cae
cae.request_history(model, 'Step-1', {'CENTER': ('U2', 'V2'), 'MODEL': ('ALLKE',)}, points=1000)
```

An `.odb` from elsewhere can be exported by hand (use the Abaqus version that wrote it):

```bash
abaqus python abqhist/extract.py path/to/*.odb            # -> results/
abaqus python abqhist/extract.py my.odb --out other/results
```

Set `ABQHIST_RESULTS` to read and write a different results folder.

## API

| Function | Returns |
|---|---|
| `ah.jobs(results=None)` | One row per job, indexed by job name: procedure and material data |
| `ah.load(jobs=None, results=None)` | Long DataFrame: `job, step, region, set, label, ip, variable, step_time, total_time, value`, plus `procedure, E, nu, ...` |
| `ah.variables(df)` | Available `(set, region, variable)` combinations |
| `ah.select(df, variable, where, jobs)` | Filtered rows |
| `ah.wide(df, job)` | Matrix: time × (set, region, variable) |
| `ah.plot(df, variable, where, jobs, label, x, scale, xscale, ax)` | Overlaid curves; returns the matplotlib axis |

`results` is the results folder. If it is not given, `abqhist` uses `$ABQHIST_RESULTS`, and if that isn't set, `results/` in the repository. `where` is a set name (case-insensitive) or part of a region name. `label` is a format string over any column: `'{job}'`, `'{procedure}'`, `'E = {E:g}'`.

## Examples

| Script | Jobs | What it demonstrates |
|---|---|---|
| [`models/cantilever.py`](models/cantilever.py) | Cantilever-Static, -ImplicitDyn, -Explicit | One model in three procedures |
| [`models/e_study.py`](models/e_study.py) | EStudy-E070, -E140, -E210 | A parameter study: one build function, a loop over E |
| [`models/drop_test.py`](models/drop_test.py) | Drop-V5, Drop-V10 | Axisymmetric impact on a rigid floor with contact |

The examples are checked against hand calculations:

- **Cantilever, static:** tip deflection 0.1918 mm against 0.1905 mm from beam theory (plus shear).
- **Cantilever, dynamic:** peaks reach 2× the static value, and implicit and explicit agree.
- **E-study:** peak deflection × E is constant to within 0.03 %.
- **Drop test:** impact force 74.2 kN against ρ·c·v·A = 74.0 kN, and the contact time is 8 µs, matching 2H/c.

## Abaqus 2019 and 2024+

Everything that runs inside Abaqus is written for both Python 2.7 (Abaqus ≤ 2023) and Python 3 (Abaqus 2024+):

- **Same version for export.** The completion hook calls the same Abaqus version that ran the job (`ABA_COMMAND_FULL`). This matters because an `.odb` from 2026 cannot be read by 2019.
- **Old and new contact keywords.** `cae.contact_pair` uses the 2022+ keywords `main`/`secondary` and falls back to `master`/`slave`.
- **No pandas in Abaqus.** `abqhist.store` and `abqhist.extract` use only the standard library. `import abqhist` loads pandas only when a plotting function is used.

So far this has been tested with Abaqus 2019 only.

## Development

```bash
pip install -e .[dev]
pytest                      # 20 tests, no Abaqus needed (extract.py is tested with a fake odb)
```

## Notes

- Abaqus 2019 cannot `*Import` from an analysis that used `*Temperature` or `*Initial Conditions, type=TEMPERATURE` unless coupled temperature-displacement elements are used. Run the thermal pre-load and the following load in one analysis instead.
- The `.odb` is opened read-only. Exporting while CAE has the file open is fine.
