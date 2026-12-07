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
