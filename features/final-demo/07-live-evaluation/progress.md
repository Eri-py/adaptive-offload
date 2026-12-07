# Progress — Live Evaluation and Report Figures

## Task 1 — Restore the bird experiment into `training/analysis/birds/`
- Status: completed
- Started: 2026-12-06 23:15:22
- Completed: 2026-12-06 23:16:48
- Notes: 34 tests pass; ruff clean; mypy 9 pre-existing. RECORD_COMMAND still names the removed birds.evaluation.predictions (left unchanged; revisit in docs task).

## Task 2 — 36-cell verdict grid
- Status: completed
- Started: 2026-12-06 23:16:48
- Completed: 2026-12-06 23:18:16
- Notes: 40 tests in tests/analysis pass (6 new); ruff clean; mypy 9 pre-existing.

## Task 3 — Time windows
- Status: completed
- Started: 2026-12-06 23:18:16
- Completed: 2026-12-06 23:18:59
- Notes: 44 tests in tests/analysis pass (4 new); ruff clean; mypy 9 pre-existing.

## Task 4 — Records and metrics
- Status: completed
- Started: 2026-12-06 23:18:59
- Completed: 2026-12-06 23:21:07
- Notes: 57 tests in tests/analysis pass (13 new); ruff clean; mypy 9 pre-existing. API: analysis.live.metrics.compute_metrics -> LiveMetrics.

## Task 5 — Figures, findings file and the command
- Status: completed
- Started: 2026-12-06 23:21:07
- Completed: 2026-12-06 23:23:30
- Notes: 70 tests in tests/analysis pass (13 new); ruff clean; mypy 9 pre-existing. run(engine, windows_path, out_dir, resamples).

## Task 6 — Integration test for the live command
- Status: completed
- Started: 2026-12-06 23:23:31
- Completed: 2026-12-06 23:24:38
- Notes: 74 tests in tests/analysis pass (4 new); no production changes.

## Task 7 — Docs
- Status: completed
- Started: 2026-12-06 23:24:38
- Completed: 2026-12-06 23:27:48
- Notes: First attempt damaged findings/birds.md (non-unique anchor); reverted with the user's OK and redone with unique, count-checked replacements. coding-guidelines lists training/analysis/.

## Task 8 — Regression test run
- Status: completed
- Started: 2026-12-06 23:27:48
- Completed: 2026-12-06 23:28:25
- Notes: training 330 passed, ruff clean, mypy 9 pre-existing; server 39 passed, ruff+mypy clean; database 4 passed, mypy clean; app 144 Jest + tsc clean.
