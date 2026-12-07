# Learnings


## Task 1 — Replay computation

- `TooFewScansError` is reused from `analysis.latency.fit` (same message and `.count`), not redefined; Tasks 2-3 should import it from there.
- A null `predicted_round_trip_ms` arrives as NaN once coerced to float; `predicted <= remaining` is then False, which is exactly the app's "keep" behaviour, so no separate null branch is needed (the comparison runs under `np.errstate(invalid="ignore")`).
- `BUDGETS_MS` includes `None` as its last entry, so "No budget" is last by construction; `BudgetResult.met` / `met_ci` are None for it.
- Public API for later tasks: `compute_replay(scans, model, resamples) -> ReplayResults`, `load_model(path) -> RoundTripModel | None`, `SKIPPED_REASON`.
