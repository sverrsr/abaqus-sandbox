# Domain glossary

Terms used in code, docs and discussions about abqhist.

**Job**: one Abaqus analysis run. Its name (e.g. `EStudy-E070`) identifies it everywhere: `.odb`, results files, the `job` column.

**History output**: Abaqus output of a few variables at a few points over time (`*Output, history`). Its opposite, field output (whole model at a few times), is not handled.

**History point**: where a history value is recorded: a node, an element integration point, or the whole model.

**Set name**: the name a history point is known by after export: the smallest user-defined set containing it (part sets win ties). Sets Abaqus generates itself (`WarnNodeBc…`, `REFERENCE_POINT_…`, names with spaces) are never used. Whole-model output gets **MODEL**. This is what `where=` matches first.

**Region**: Abaqus' own name for a history point (`Node BEAM-1.729`, `Element BEAM-1.569 Int Point 1`, `Assembly ASSEMBLY`). `where=` falls back to matching part of it.

**Curve**: one history variable at one history point in one job: `(job, region, variable)` over time.

**Results store**: the folder of exported jobs (`results/` by default) and its format: `<job>_history.csv` and `<job>_meta.json`. Owned by `abqhist/store.py`.

**Job info**: per-job columns from the meta file: `procedure` (e.g. `Dynamic, Explicit`) and material properties (`E`, `nu`, `rho`, `alpha`; prefixed `STEEL.E` when a model has several materials).

**Export hook**: `jobs/abaqus_v6.env` → `onJobCompletion`, which exports every job run in `jobs/` with the Abaqus version that ran it.

**History request convention**: history output only on named sets, a fixed number of points per curve in Explicit, and the default `H-Output-1` removed (`abqhist.cae.request_history`).
