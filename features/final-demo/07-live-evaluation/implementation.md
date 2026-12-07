# Live Evaluation and Report Figures — Implementation Plan

## Summary

Two training-side commands that write report figures into `findings/`. The
first turns the detection app's recorded scans (`detection_scans`), labelled
by a committed time-windows file, into `findings/live-evaluation.md` plus
figures, with bootstrap intervals. The second regenerates the birds four-panel
boundary figure and adds a 36-cell verdict grid. It uses a trimmed copy of
the deleted bird code, restored from git history into `training/analysis/birds/`.

## Approach & Key Decisions

- **One new package, `training/analysis/`.** It has two subpackages:
  - `analysis/birds/`: only what the two bird figures need.
  - `analysis/live/`: the live evaluation.

  Nothing returns under `training/birds/`. `training/pyproject.toml`'s package
  include gains `analysis*`.
- **Bird code is restored, not rewritten.** The files come from commit
  `52c0cb4~1` (`git show 52c0cb4~1:training/birds/...`), trimmed:
  - Drop MLflow tracking, the torchvision-importing `config.py` and the
    training/export modules.
  - Keep only the constants and helpers that `budget_experiment` needs.
  - The old tests are restored alongside, retargeted, so the logic is
    unchanged and the existing tests still prove it.
- **Live analysis is pure functions over a DataFrame.** The database read
  happens in one place. Everything after it can be unit-tested with synthetic
  rows, and the ephemeral-Postgres fixture
  (`training/tests/conftest.py::postgres_engine`) covers the read itself
  ("CLAUDE.md → Infrastructure": tests only create and drop disposable DBs).
- **Writing happens last.** Each command reads and validates everything
  (windows, records) before it writes any file. That gives "bad windows write
  nothing" and keeps a re-run identical. The bootstrap uses a fixed seed.
- **Neither command is run against the real database in this plan.** Postgres
  and the server are the user's, and migration 0008 isn't applied. The user
  runs both after the phone session. The commands are proven end to end on the
  ephemeral fixture.

## Out of Scope

From the spec:
- No app, server or schema change, and no migration 0009.
- No phone session, infrastructure start/stop or migration run.
- No A8 report, slides or video.
- No re-tuning of the threshold.
- No comparison with A7's simulated network formula.
- No refresh of the `findings/birds.md` result tables.
- No other bird code is restored.

The plan also defers:
- Generating the real `findings/live-evaluation.md` and bird PNGs. The user
  runs the two commands, and the plan documents how.
- The MLflow run the old bird experiment logged.

## Dependencies and Configuration

None. The plan adds no packages: `matplotlib`, `pandas`, `numpy` and
`sqlalchemy` are already training dependencies. It needs no migration, since
it reads the existing `bird_predictions` and `detection_scans` tables.
`DATABASE_URL` comes from `training/.env`, as in `coco/cascade/evaluate.py`.

## Files Changed

| Path | Action | Purpose | Why |
|------|--------|---------|-----|
| `training/pyproject.toml` | edit | Package `analysis*` | New package |
| `training/analysis/__init__.py` | add | Package docstring | New analysis area |
| `training/analysis/birds/__init__.py` | add | Subpackage | Bird figures |
| `training/analysis/birds/records.py` | add | Read and align stored bird predictions (from `birds/evaluation/{records,store,summary}.py`, trimmed) | `budget_experiment` input |
| `training/analysis/birds/conditions.py` | add | Restored cost model | Unchanged logic |
| `training/analysis/birds/policies.py` | add | Restored bands, oracle and outcomes | Unchanged logic |
| `training/analysis/birds/boundary_plot.py` | add | Restored four-panel figure | Unchanged logic |
| `training/analysis/birds/budget_experiment.py` | add | Restored experiment, no tracking, writing both figures | The command |
| `training/analysis/birds/grid_plot.py` | add | 36-cell verdict grid figure | New figure |
| `training/analysis/live/__init__.py` | add | Subpackage | Live evaluation |
| `training/analysis/live/windows.py` | add | Load, validate and apply time windows | Condition labels |
| `training/analysis/live/records.py` | add | Read `detection_scans` into a DataFrame | Single DB touchpoint |
| `training/analysis/live/metrics.py` | add | Path split, latency, accuracy cost, compute saved, prediction error, bootstrap | The numbers |
| `training/analysis/live/figures.py` | add | Live PNGs | The figures |
| `training/analysis/live/report.py` | add | Write `findings/live-evaluation.md` | The findings |
| `training/analysis/live/evaluate.py` | add | The command: validate, read, compute, then write | Entry point |
| `training/tests/analysis/**` | add | Tests mirroring the package (restored bird tests plus new ones) | Testing bar |
| `findings/live-evaluation-windows.csv` | add | Header-only template `label,start,end` | The user fills it in during the session |
| `findings/birds.md` | edit | Regenerate command, link to the grid figure | Spec "Outputs" |
| `.claude/coding-guidelines.md` | edit | List `training/analysis/` in the layout | Keep the guide accurate |

## Tasks

### Task 1 — Restore the bird experiment into `training/analysis/birds/`

- **Objective:** Bring back the code behind the birds four-panel figure, trimmed and importable, with its tests passing.
- **Files:**
  - `training/pyproject.toml`
  - `training/analysis/__init__.py`
  - `training/analysis/birds/{__init__,records,conditions,policies,boundary_plot,budget_experiment}.py`
  - `training/tests/analysis/__init__.py`
  - `training/tests/analysis/birds/` (`__init__.py` plus the restored tests)
- **Details:**
  - **Source.** Take the files from git with `git show 52c0cb4~1:<path>`:
    - `training/birds/router/{conditions,policies,boundary_plot,budget_experiment}.py`
    - `training/birds/evaluation/{records,store,summary}.py`
    - `training/birds/config.py`
    - tests `training/tests/birds/router/test_{conditions,policies,boundary_plot,budget_experiment}.py`, plus any `training/tests/birds/evaluation/test_*` covering the helpers you keep
  - **`analysis/birds/records.py`** holds only what `budget_experiment` imports:
    - `DATASET_NAME`
    - `read_predictions` (it reads `common.models.BirdPrediction`, which still exists)
    - `align_models` and `CONFIDENCE_MEASURES`
    - `MODEL_NAMES = ("small", "large")`
    - `ENV_PATH` (`training/.env`)
  - **No torchvision, MLflow or `shared.tracking` imports.** Remove `tracked_metrics` and the `tracking.run` block from `run_on_engine`.
  - Rewrite imports from `birds.*` to `analysis.birds.*`. Keep all experiment logic and constants unchanged.
  - **Figure path.** Change `DEFAULT_FIGURE` to `findings/birds-latency-budget-boundary.png` (the repo root `findings/`).
  - **Tests.** Restore and retarget them; drop only assertions about removed tracking.
  - Add `"analysis*"` to `[tool.setuptools.packages.find] include`.
  - In the docstrings, say the code was restored from the removed `training/birds/` for the A8 figures.
- **Success criteria:**
  - `python -m analysis.birds.budget_experiment --help` works from `training/`.
  - Nothing exists under `training/birds/`.
  - The restored tests pass. `cd training && ruff check . && mypy .` adds no new errors (9 are pre-existing).

### Task 2 — 36-cell verdict grid

- **Objective:** Add a figure with one verdict per reported cell (4 budgets × 3 networks × 3 local costs), written by the same command.
- **Files:**
  - `training/analysis/birds/grid_plot.py`
  - `training/analysis/birds/budget_experiment.py`
  - `training/tests/analysis/birds/test_grid_plot.py`
  - `training/tests/analysis/birds/test_budget_experiment.py`
- **Details:**
  - **Where the verdicts come from.** `run_experiment` already returns per-cell `CellResult`s for each budget × named condition × `MARKED_LOCAL_MS`, which gives the 36 cells. Each cell's verdict is the one `findings/birds.md` "Usefulness verdicts" uses. The cascade is "useful" when the 95% bootstrap interval of its on-time accuracy minus budget-only's lies entirely above zero. "Cascade worse" means the interval is entirely below zero. Otherwise it is "not useful". Use the interval the experiment already computes for `FIGURE_MEASURE`.
  - **`grid_plot.py`** takes plain data (budgets, condition names, local costs, verdict and band per cell) and draws:
    - one heatmap of rows = budget × network and columns = local cost
    - fill colour by verdict, with the band name written in each cell
    - a legend
  - No DB import, so it can be tested with synthetic input.
  - **CLI.** `budget_experiment` gains `--grid-figure` (default `findings/birds-36-cell-grid.png`) and writes it after the boundary figure.
- **Success criteria:**
  - The grid test on synthetic input checks 36 cells, the verdict colours and the band labels, and that the PNG is written.
  - An experiment test on the existing synthetic records checks that the grid data has one entry per cell and that each verdict matches that cell's interval.

### Task 3 — Time windows

- **Objective:** Load, validate and apply the condition time windows.
- **Files:**
  - `training/analysis/live/__init__.py`
  - `training/analysis/live/windows.py`
  - `findings/live-evaluation-windows.csv`
  - `training/tests/analysis/live/__init__.py`
  - `training/tests/analysis/live/test_windows.py`
- **Details:**
  - **The file** is CSV with header `label,start,end`. Times are ISO 8601 with a UTC offset (e.g. `2026-12-07T14:05:00-05:00`). A time without an offset is an error.
  - **`load_windows(path)`** returns the windows. It raises one `ValueError` naming every bad entry, by row number and label. A window is bad if:
    - it ends at or before its start
    - it overlaps another window
    - a time is unparseable or has no offset
  - **`label_scans(df, windows)`** adds a `condition` column from `recorded_at` (timezone-aware). The window is inclusive at `start` and exclusive at `end`. It returns the labelled frame and the count of excluded scans.
  - **Template.** Commit `findings/live-evaluation-windows.csv` with only the header row.
- **Success criteria:**
  - The tests cover:
    - labelling inside a window
    - both boundaries
    - excluding scans outside every window
    - an excluded count equal to that number
    - errors for overlap, a reversed window and a missing offset, naming the bad rows
    - a header-only file giving zero windows and every scan excluded

### Task 4 — Records and metrics

- **Objective:** Read `detection_scans`, then compute every live number with bootstrap intervals.
- **Files:**
  - `training/analysis/live/records.py`
  - `training/analysis/live/metrics.py`
  - `training/tests/analysis/live/test_records.py`
  - `training/tests/analysis/live/test_metrics.py`
- **Details:**
  - **`read_scans(engine)`** selects every `common.models.DetectionScan` row into a DataFrame, one column per model field.
    - Values: `path` ∈ {`phone`, `server`, `phone_kept`}; `reason` ∈ {`confident`, `fits`, `no_budget`, `over_budget`, `no_estimate`, `server_failed`}.
  - **`metrics.py`** has pure functions over the labelled frame. Each result carries its `n`. A group with `n == 0` returns a "no data" value (e.g. `None`), never 0.
  - **Path split**, per condition and overall:
    - shares of `phone`, `server` and `phone_kept`
    - `phone_kept` split by reason (`over_budget`, `no_estimate`, `server_failed`)
    - `server` with reason `no_budget` counts as server
  - **Latency**, per condition and path:
    - total wait (median, p90, the values for plotting)
    - the budget-met share over scans with a non-null `budget_ms`
    - the median phone time per stage (`phone_prepare_ms`, `phone_decode_ms`, `phone_model_ms`, `phone_postprocess_ms`)
    - a per-scan check that `phone_decode_ms + phone_model_ms + phone_postprocess_ms == phone_ms` within 0.01 ms (this is `phoneMsOf` in `app/services/detectionScanRecord.ts`). `phone_prepare_ms` is shown as its own stage, outside `phone_ms`. Report the count of scans that fail the check.
  - **Accuracy cost.** Over `photo_source == 'sample'` scans with non-null `phone_found`, `server_found` and `known_objects`:
    - Σ `phone_found`, Σ `server_found` and Σ `known_objects`
    - accuracy given up = (Σ `server_found` − Σ `final_found`) / Σ `known_objects`, where `final_found` is `server_found` for `path == 'server'` and `phone_found` otherwise
  - **Compute saved:**
    - avoided calls = scans with `path == 'phone'`
    - GPU saved = avoided calls × the median of non-null `server_compute_ms` in the analysed scans ("no data" if there is none)
    - uploads saved = Σ `payload_bytes` over avoided calls
    - the share of server calls avoided = avoided calls / all analysed scans
  - **Prediction error.** Over scans with both `predicted_round_trip_ms` and `server_round_trip_ms` non-null: error = measured − predicted, with the median, mean absolute and p90 absolute error, overall and per condition. Also report the count of scans that reached the server (`server_round_trip_ms` non-null) but had no prediction.
  - **Bootstrap.** `bootstrap_ci(values or rows, statistic, seed=0, resamples=10_000)` gives a percentile 95% interval by resampling scans. Use it for:
    - the share of calls avoided
    - accuracy given up (a ratio of sums, so resample rows)
    - the budget-met rate
    - the median prediction error

    It is deterministic for a given seed.
- **Success criteria:**
  - The metrics tests use hand-built frames whose expected counts, sums and shares are worked out by hand:
    - every measure matches those expected values
    - "no data" groups give `None`
    - the bootstrap is identical across two calls, and its interval contains the point estimate
  - The records test writes `DetectionScan` rows with `postgres_engine` and reads them back with the right types.

### Task 5 — Figures, findings file and the command

- **Objective:** Render the live figures and `findings/live-evaluation.md` from one command, which validates everything before writing.
- **Files:**
  - `training/analysis/live/figures.py`
  - `training/analysis/live/report.py`
  - `training/analysis/live/evaluate.py`
  - `training/tests/analysis/live/test_figures.py`
  - `training/tests/analysis/live/test_report.py`
- **Details:**
  - **Figures.** `figures.py` writes PNGs with matplotlib `Agg`, as in `coco/router/budget_plot.py`:
    1. Path split: stacked bars per condition, with the kept reasons shaded.
    2. Total wait per scan by condition, coloured by path, with each scan's budget marked; the budget-met share goes in the title.
    3. Median phone time by stage per condition.
    4. Accuracy cost: phone vs. server found-of-known.
    5. Predicted vs. measured round trip: a scatter with y = x, coloured by condition.

    A panel or group with no data draws the text "no data" instead of being blank.
  - **Findings file.** `report.py` builds the markdown text, with:
    - the windows table
    - the analysed and excluded counts
    - each section's numbers, with `n` and `[low, high]` intervals
    - "no data" where it applies
    - links to the PNGs by relative name
    - the exact commands to regenerate the file
  - **The command.** `evaluate.py main()`, run as `python -m analysis.live.evaluate [--windows PATH] [--out-dir PATH]` (defaults `findings/live-evaluation-windows.csv` and `findings/`):
    1. load the windows (stop on error before anything else)
    2. `load_dotenv(training/.env)`, then `get_engine()` and `read_scans`
    3. label, compute and render everything in memory
    4. only then write the PNGs and `live-evaluation.md`

    With zero labelled scans it writes a findings file that says "no data" and exits 0. Factor a `run(engine, windows_path, out_dir)` for tests.
- **Success criteria:**
  - The figure tests on synthetic frames check that each PNG is written, including when a group is empty.
  - The report test checks that the numbers, `n`, the intervals, the excluded count and "no data" appear as given.

### Task 6 — Integration test for the live command

- **Objective:** Prove the read → label → compute → write path end to end on real Postgres.
- **Files:** `training/tests/analysis/live/test_evaluate.py`
- **Details:**
  - Use `postgres_engine` and insert about a dozen `DetectionScan` rows:
    - across two windows, plus some rows outside both
    - all three paths and every kept reason
    - some other-path sample scans
  - Write a windows CSV in `tmp_path` and call `run(engine, windows, tmp_path)`.
  - Also cover a run whose bad windows file raises and leaves `tmp_path` empty, and a run with an empty table that writes the "no data" findings and does not raise.
- **Success criteria:**
  - The findings file's path-split counts, excluded count, accuracy sums and server-reaching count match the inserted rows.
  - Every PNG exists.
  - A re-run gives byte-identical markdown.
  - All three cases pass.

### Task 7 — Docs

- **Objective:** Point the docs at the new commands.
- **Files:**
  - `findings/birds.md`
  - `.claude/coding-guidelines.md`
- **Details:**
  - **`findings/birds.md`:**
    - In "Regenerating this section", replace the `birds.router.budget_experiment` command with `python -m analysis.birds.budget_experiment --server-compute-ms 6.731`. It writes `findings/birds-latency-budget-boundary.png` and `findings/birds-36-cell-grid.png`. Note that the prediction-recording commands belonged to the removed code; the predictions are already stored.
    - Under "Usefulness verdicts", add a link and one sentence for the 36-cell grid figure. Do not change any numbers.
    - Update the removal note at the top to say the figure code lives in `training/analysis/birds/`.
  - **`.claude/coding-guidelines.md`:** in the `training/` layout, add `training/analysis/`: report analysis (birds figures restored from the removed attempt, and the live phone-session evaluation).
- **Success criteria:**
  - The links and commands in both files name paths that exist.

### Task 8 — Regression test run

- **Objective:** Run every test that exercises code added or modified in this plan, and confirm all pass.
- **Files:** none changed
- **Success criteria:**
  - `cd training && pytest` passes, `ruff check .` is clean, and `mypy .` shows only the 9 pre-existing errors.
  - The database, server and app suites still pass. They are untouched, as a sanity check.
