# Learnings


## Task 1

- On-time found is the sum of `credited * (wait <= budget)` over the sum of known objects; it reuses one two-column row matrix (on-time found, known) so `bootstrap_ci` resamples by scan. New seeds 17, 18, 19 (cascade, phone, server).
- `Baseline` now carries `on_time: tuple[OnTimeFound, ...]` (one entry per limited budget) for both baselines; `BudgetResult` gets `on_time_found` and `on_time_found_ci`, both None without a budget.
- Always-server's wait is `server_round_trip_ms` alone; its found share and interval are unchanged, only the waits and the budget-met shares move.

## Review fixes (S1-S3, N1-N3)

- The figure legend now sits outside the axes (`bbox_to_anchor=(1.02, 1)`, figure widened to 10 in); `tight_layout` makes room for it, and PNG saves stay deterministic.
- The figure test reads the plotted y-data (`Line2D.get_ydata`) rather than labels, so a wrong aggregate (min, one baseline, found share) now fails it.
- `findings/cascade-replay.png` was not regenerated: that needs the real database, which this fix must not touch. The user needs to rerun `python -m analysis.replay.run` to pick up the new legend.
