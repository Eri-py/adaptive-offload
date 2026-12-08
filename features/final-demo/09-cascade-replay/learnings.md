# Learnings


## Task 1 — Replay computation

- `TooFewScansError` is reused from `analysis.latency.fit` (same message and `.count`), not redefined; Tasks 2-3 should import it from there.
- A null `predicted_round_trip_ms` arrives as NaN once coerced to float; `predicted <= remaining` is then False, which is exactly the app's "keep" behaviour, so no separate null branch is needed (the comparison runs under `np.errstate(invalid="ignore")`).
- `BUDGETS_MS` includes `None` as its last entry, so "No budget" is last by construction; `BudgetResult.met` / `met_ci` are None for it.
- Public API for later tasks: `compute_replay(scans, model, resamples) -> ReplayResults`, `load_model(path) -> RoundTripModel | None`, `SKIPPED_REASON`.

## Task 2 — Findings report and figure

- `ReplayResults` carries no scan times, so `build_report(results, first_scan_at, last_scan_at)` takes them as arguments; Task 3 should pass ISO strings from the raw (pre-filter) scans' `recorded_at`, as `analysis.latency.fit` does.
- `build_report` embeds `![...](cascade-replay.png)` under "Replay by budget"; `save_figure` strips the Software metadata so PNG reruns are byte-identical (tested).
- mypy needs `budget_ms is not None` filtering when building the x list for plotting (`int | None` is not accepted by `Axes.plot`).

## Task 3 — Command and integration test

- `run` reads the time range from `filter_usable(scans).frame["recorded_at"]` (first and last usable scan), not the raw scans, and passes ISO strings to `build_report`; `filter_usable` is called twice (once inside `compute_replay`), which is cheap.
- `DEFAULT_RESAMPLES` lives in `analysis.live.metrics`; mypy rejects importing it via `analysis.replay.replay` (not re-exported).
- Rows with a null `phone_found`/`server_found` or `known_objects` of 0 still pass `read_calibration_scans`, so they count as left out in the replay; the too-few test confirms no findings directory is created.

- B1/S1: `read_calibration_scans` filters nulls in SQL, so left-out must be computed against a separate `COUNT(*)` of all calibration rows (`count_calibration_scans` in `run.py`), passed to `compute_replay` as `calibration_total`. The held-out set must split the raw reader frame at `int(len * FIT_FRACTION)` before the usable filter, otherwise it drifts from the fit's test scans whenever a row is left out.

- `load_model` now returns `LoadedModel(model, reason)`, mirroring `parseRoundTripModel`: a missing key, wrong version, null model, bad or non-finite field (bools excluded) or invalid JSON is "no model" with a reason that flows through `compute_replay(no_model_reason=...)` into `skipped_reason`. It never raises on content.
- Adding the always-server budget-met line to the figure is covered by a label check on the axes lines, not by pixel comparison.
