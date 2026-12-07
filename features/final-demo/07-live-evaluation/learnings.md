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

## Task 4 (records and metrics)

- `read_scans` is `pd.read_sql(select(DetectionScan), connection)`: nullable ints (`phone_found`, `known_objects`) come back as float with NaN, timestamps as tz-aware datetimes, `budget_met` as bool. Metrics coerce through `pd.to_numeric` so hand-built frames with `None` also work.
- Result shape: every metric returns a dict keyed by condition plus `OVERALL` ("overall"); latency is nested `condition -> path` with `ALL_PATHS` ("all") for every path together. Empty groups are `None` (latency, accuracy, compute saved, path split); `PredictionError` is always present with `None` statistics when `n == 0`, because it still carries the unpredicted-server count.
- `bootstrap_ci` takes a 1-D or 2-D array and a statistic over the resampled array; the accuracy ratio resamples rows of (server_found, final_found, known_objects). Tests pass `resamples=300` for speed; the default is 10_000.
- Gate: ruff clean, mypy 9 pre-existing errors (a `to_numpy` return needed an annotated local to avoid `no-any-return`), 57 tests in `tests/analysis` pass.

## Task 5 (figures, findings file and the command)

- `figures.render_figures(df, metrics)` returns `{file name: Figure}` in memory; `save_figures` writes and closes them (PNG `Software` metadata set to None). `evaluate.run(engine, windows_path, out_dir, resamples=DEFAULT_RESAMPLES)` loads windows first, then reads, labels, computes, renders and builds the text, and only then writes; `main()` also validates the windows before `load_dotenv`/`get_engine`.
- `build_report(windows, metrics, analysed, excluded)` has no generation time, so identical data gives an identical file. With `analysed == 0` it keeps the windows section and the regenerate commands and says "no data" in between.
- Figure 1 shades the kept reasons by alpha; an unknown kept reason gets an "other" segment so bars still sum to 1. The `run` tests use `postgres_engine` and reuse `_scan` from `test_records.py` and `_full_frame` from `test_figures.py`.
- Gate: ruff clean, mypy 9 pre-existing errors, 70 tests in `tests/analysis` pass.

## Task 6 (integration test for the live command)

- `tests/analysis/live/test_evaluate.py` inserts 11 scans (9 in the two windows, 2 outside; one at exactly the lte end to pin the exclusive end) and asserts path-split rows, the accuracy row (6 samples, 9/17/14 of 21, 14.3%), the prediction row (n=3, 2 reached the server unpredicted), PNG sizes, and byte-identical re-run markdown. Its `_section` helper slices the markdown by `## heading` so assertions stay table-local.
- No production bugs found. Gate: ruff clean, mypy 9 pre-existing errors, 74 tests in `tests/analysis` pass.

## Task 7 — docs
- `findings/birds.md` repeats code blocks (`python -m birds.evaluation.predictions` appears twice). The first edit sliced between non-unique anchors and deleted ~180 lines; it was reverted to HEAD with the user's OK and the edits redone, each matched on a string that occurs exactly once (count asserted).

## applyReview
- `compute_metrics` and every live metric take an optional `conditions` list; `evaluate` passes the window labels in file order, so a window with no scans flows through the "no data" paths and condition order is stable. `read_scans` orders by `recorded_at, id`, so bootstrap intervals don't depend on Postgres heap order.
- Accuracy cost returns n=0 (not None) when a condition has only toggle-off samples, so its "samples without the other path" count isn't lost.
- Hand-built test frames need `server_compute_ms` assigned for any report test of the median's "n=" text.
- `RECORD_COMMAND` in `analysis/birds` is now a sentence pointing at findings/birds.md, not a command; don't wrap it in "Run ... first".
