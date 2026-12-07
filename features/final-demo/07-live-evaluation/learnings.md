# Learnings — Live Evaluation and Report Figures

## Task 1 — birds restore

- `analysis/birds/records.py` also holds a private `_numeric_photo_id` (inlined from the old `evaluation/records.py`) because `read_predictions` and `align_models` both order by it. `write_predictions`, `PhotoPrediction`, `summary`, `store` tests were not restored; the budget-experiment and records tests seed `bird_predictions` by adding `common.models.BirdPrediction` rows directly.
- `RECORD_COMMAND` in `budget_experiment.py` (and `_RECORD_COMMAND` in `records.py`) still names `python -m birds.evaluation.predictions`, which no longer exists. Left unchanged per "keep constants unchanged"; the tests assert the string is in the error. Change both together if the message should point elsewhere.
- `DEFAULT_FIGURE` uses `parents[3]` from `training/analysis/birds/` to reach the repo-root `findings/`.
- Gate: `ruff check .` clean, mypy still exactly 9 pre-existing errors, 34 tests in `tests/analysis` pass (postgres_engine tests ran, not skipped).

## Task 2 (36-cell verdict grid)

- Verdict logic lives in `grid_plot.classify_verdict(ci_low, ci_high)` (above zero = useful, below zero = cascade worse, else not useful); `budget_experiment.verdict_grid(results)` builds the plain `GridData` from `run_experiment`'s results using `FIGURE_MEASURE`'s `vs_budget_only` interval. `run_experiment`'s return signature is unchanged.
- `run_on_engine` gained an optional `grid_figure_path` (default None, so existing callers/tests are unaffected); the CLI passes `--grid-figure` (default `findings/birds-36-cell-grid.png`).
- `BootstrapResult.useful` is only "lower bound > 0", so it cannot tell "not useful" from "cascade worse"; the three-way split needs the interval itself.
- Gate: ruff clean, mypy 9 pre-existing errors, 40 tests in `tests/analysis` pass.

## Task 3 (time windows)

- `load_windows` returns `Window(label, start, end, row)` dataclasses; `row` is the 1-based data row (header excluded) used in error messages. Per-row problems (bad/offset-less time, reversed) and overlaps are collected together into one ValueError; overlap is only checked among otherwise-valid windows.
- A wrong header also raises ValueError. `datetime.fromisoformat` accepts `Z` on Python 3.11+, which counts as an offset.
- `label_scans` returns a new frame of in-window rows only (excluded dropped) plus the excluded count; it expects `recorded_at` to be tz-aware.
- Gate: ruff clean, mypy 9 pre-existing errors, 4 new tests pass.
