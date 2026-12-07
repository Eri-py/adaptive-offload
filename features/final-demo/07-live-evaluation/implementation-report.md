# Live Evaluation and Report Figures — Implementation Report

- **Feature:** Live Evaluation and Report Figures (spec 07 of the final demo)
- **Feature directory:** `features/final-demo/07-live-evaluation/`
- **Branch:** `feature/final-demo-07-live-evaluation`, cut from `main`

## Tasks

| # | Task | Outcome |
|---|------|---------|
| 1 | Restore the bird experiment into `training/analysis/birds/` | completed |
| 2 | 36-cell verdict grid | completed |
| 3 | Time windows | completed |
| 4 | Records and metrics | completed |
| 5 | Figures, findings file and the command | completed |
| 6 | Integration test for the live command | completed |
| 7 | Docs | completed (after one failed attempt; see Notable events) |
| 8 | Regression test run | completed |

## Files changed

From `git diff --name-status main...HEAD`, with the workflow artifacts left out.

### Added (34)

- `features/final-demo/07-live-evaluation/spec.md`
- `features/final-demo/07-live-evaluation/implementation.md`
- `findings/live-evaluation-windows.csv`
- `training/analysis/__init__.py`
- `training/analysis/birds/__init__.py`
- `training/analysis/birds/boundary_plot.py`
- `training/analysis/birds/budget_experiment.py`
- `training/analysis/birds/conditions.py`
- `training/analysis/birds/grid_plot.py`
- `training/analysis/birds/policies.py`
- `training/analysis/birds/records.py`
- `training/analysis/live/__init__.py`
- `training/analysis/live/evaluate.py`
- `training/analysis/live/figures.py`
- `training/analysis/live/metrics.py`
- `training/analysis/live/records.py`
- `training/analysis/live/report.py`
- `training/analysis/live/windows.py`
- `training/tests/analysis/__init__.py`
- `training/tests/analysis/birds/__init__.py`
- `training/tests/analysis/birds/test_boundary_plot.py`
- `training/tests/analysis/birds/test_budget_experiment.py`
- `training/tests/analysis/birds/test_conditions.py`
- `training/tests/analysis/birds/test_grid_plot.py`
- `training/tests/analysis/birds/test_policies.py`
- `training/tests/analysis/birds/test_records.py`
- `training/tests/analysis/live/__init__.py`
- `training/tests/analysis/live/test_evaluate.py`
- `training/tests/analysis/live/test_figures.py`
- `training/tests/analysis/live/test_metrics.py`
- `training/tests/analysis/live/test_records.py`
- `training/tests/analysis/live/test_report.py`
- `training/tests/analysis/live/test_windows.py`

### Edited (3)

- `.claude/coding-guidelines.md`
- `findings/birds.md`
- `training/pyproject.toml`

## Tests

### Unit

| File | Tests | Covers |
|------|------:|--------|
| `training/tests/analysis/birds/test_conditions.py` | 4 | Restored cost model (transfer, offload cost, named conditions) |
| `training/tests/analysis/birds/test_policies.py` | 3 | Restored bands, oracle and outcomes |
| `training/tests/analysis/birds/test_boundary_plot.py` | 6 | Restored four-panel boundary figure |
| `training/tests/analysis/birds/test_grid_plot.py` | 4 | Verdict classification, 36 cells with colours and band labels, missing-cell rejection, PNG written |
| `training/tests/analysis/live/test_windows.py` | 4 | Window labelling and boundaries, exclusion count, header-only file, errors naming bad rows |
| `training/tests/analysis/live/test_metrics.py` | 11 | Path split, latency, accuracy cost, compute saved, prediction error, "no data", bootstrap determinism |
| `training/tests/analysis/live/test_figures.py` | 5 | Every PNG written, "no data" panels, output directory created |

### Integration

| File | Tests | Covers |
|------|------:|--------|
| `training/tests/analysis/birds/test_records.py` | 5 | Reading and aligning stored bird predictions on an ephemeral Postgres |
| `training/tests/analysis/birds/test_budget_experiment.py` | 18 | The restored experiment on synthetic stored predictions, plus grid data (one entry and matching verdict per cell) |
| `training/tests/analysis/live/test_records.py` | 2 | Reading `detection_scans` back with the right types, and an empty table |
| `training/tests/analysis/live/test_report.py` | 8 | Findings text (numbers, n, intervals, "no data", excluded count, links, determinism), plus three `run` cases on Postgres |
| `training/tests/analysis/live/test_evaluate.py` | 4 | End to end on Postgres: 11 scans over two windows, a byte-identical re-run, a bad windows file that writes nothing, and an empty table |

All tests pass: training 330 (74 of them in `tests/analysis`), server 39, database 4, app 144.

## Commits

`main..HEAD` on `feature/final-demo-07-live-evaluation`: `809b1f7` (spec) through `ef16c2a` (task 7).

## Notable events

- **Task 7 failed on its first attempt.** The implementer's edit matched a code block that appears twice in `findings/birds.md` and deleted about 180 uncommitted lines. Its `git checkout` revert was refused by the permission check. With the user's OK, the file was restored to `HEAD` and the four edits were redone, each matched on text that occurs once.
- **Neither command has been run against the real database.** Migration 0008 isn't applied and the phone session hasn't happened, so `findings/live-evaluation.md`, the regenerated boundary figure and `findings/birds-36-cell-grid.png` don't exist yet. The user generates them.
