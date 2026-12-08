# Learnings


## Task 1

- On-time found is the sum of `credited * (wait <= budget)` over the sum of known objects; it reuses one two-column row matrix (on-time found, known) so `bootstrap_ci` resamples by scan. New seeds 17, 18, 19 (cascade, phone, server).
- `Baseline` now carries `on_time: tuple[OnTimeFound, ...]` (one entry per limited budget) for both baselines; `BudgetResult` gets `on_time_found` and `on_time_found_ci`, both None without a budget.
- Always-server's wait is `server_round_trip_ms` alone; its found share and interval are unchanged, only the waits and the budget-met shares move.
