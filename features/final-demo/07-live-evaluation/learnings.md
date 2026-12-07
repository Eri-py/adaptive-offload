# Learnings — Live Evaluation and Report Figures

## Task 1 — birds restore

- `analysis/birds/records.py` also holds a private `_numeric_photo_id` (inlined from the old `evaluation/records.py`) because `read_predictions` and `align_models` both order by it. `write_predictions`, `PhotoPrediction`, `summary`, `store` tests were not restored; the budget-experiment and records tests seed `bird_predictions` by adding `common.models.BirdPrediction` rows directly.
- `RECORD_COMMAND` in `budget_experiment.py` (and `_RECORD_COMMAND` in `records.py`) still names `python -m birds.evaluation.predictions`, which no longer exists. Left unchanged per "keep constants unchanged"; the tests assert the string is in the error. Change both together if the message should point elsewhere.
- `DEFAULT_FIGURE` uses `parents[3]` from `training/analysis/birds/` to reach the repo-root `findings/`.
- Gate: `ruff check .` clean, mypy still exactly 9 pre-existing errors, 34 tests in `tests/analysis` pass (postgres_engine tests ran, not skipped).
