# Implementation report — Cascade replay on the calibration scans

- **Feature:** Cascade replay on the calibration scans
- **Directory:** `features/final-demo/09-cascade-replay/`

## Tasks

| Task | Outcome |
| --- | --- |
| 1 — Replay computation | completed |
| 2 — Findings report and figure | completed |
| 3 — Command and integration test | completed |
| 4 — Regression test run | completed (nothing to commit) |

## Files changed

**Added**
- `training/analysis/replay/__init__.py`
- `training/analysis/replay/replay.py`
- `training/analysis/replay/report.py`
- `training/analysis/replay/run.py`
- `training/tests/analysis/replay/__init__.py`
- `training/tests/analysis/replay/test_replay.py`
- `training/tests/analysis/replay/test_report.py`
- `training/tests/analysis/replay/test_run.py`

No existing file was edited.

## Tests

**Unit**
- `training/tests/analysis/replay/test_replay.py` (33 cases, from 28 test functions). Covers:
  - the usable-scan filter and its left-out count, and the refusal under 30 scans
  - the mirror of the app rule: a confident scan, no budget, the fits/doesn't-fit boundary including equality, and a null prediction
  - the per-budget shares, waits and calls saved
  - the baselines
  - the held-out split, and the model prediction with its ping floor
  - the skipped comparison, and determinism
- `training/tests/analysis/replay/test_report.py` (9). Covers the section headings, the budget rows with "No budget" last, the caveats, the skipped-comparison text, saving the figure, and byte-identical reruns.

**Integration**
- `training/tests/analysis/replay/test_run.py` (2), against a disposable Postgres database:
  - The end-to-end run writes both files, counts left-out scans and gives byte-identical reruns.
  - Under 30 usable scans, nothing is written.

All tests pass: `tests/analysis` gives 140 passed, and `ruff check` is clean in `training/`.

## Commits

`main..feature/final-demo-09-cascade-replay`, from b1f14f4 to 4efaf21.
