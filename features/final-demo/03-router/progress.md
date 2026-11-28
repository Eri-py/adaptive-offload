# Progress — Scan: The Router

## Task 1 — `ScanRecord` model and migration 0006
- Status: completed
- Started: 2026-11-27 20:33:13
- Completed: 2026-11-27 20:34:33
- Notes: 33 columns; migration verified field-for-field against the model (names, types, order, nullability) by an independent check. Migration not applied — the user applies it.

## Task 2 — `request_id` on the classify response
- Status: completed
- Started: 2026-11-27 20:34:33
- Completed: 2026-11-27 20:35:47
- Notes: Logger generates and returns the row id; null on the swallowed-exception path. 32 tests still passing, no new test functions (assertions added to existing ones).

## Task 3 — The record endpoint
- Status: completed
- Started: 2026-11-27 20:35:47
- Completed: 2026-11-27 20:38:36
- Notes: 40 tests (was 32). Sent back once: the service test shipped an in-memory SQLite stand-in, which the repo rejects (coding-guidelines "No SQLite"; CLAUDE.md's exception exists to test against real Postgres) — replaced with the ephemeral `postgres_engine` fixture, table dropped for the failure case, ProgrammingError asserted. `server/tests/conftest.py` was changed outside the plan's file list: accepted, it adds a stub recorder override so no test can write to the real database via POST /scans, mirroring the existing classify-logger guard.

## Task 4 — Record endpoint integration test
- Status: completed
- Started: 2026-11-27 20:38:36
- Completed: 2026-11-27 20:39:50
- Notes: 43 tests (3 added). Offload-with-join, local-without-estimate and fallback cases all round-trip through real ephemeral Postgres.

## Task 5 — Phone-side config and the pure decision modules
- Status: completed
- Started: 2026-11-27 20:39:50
- Completed: 2026-11-27 20:41:00
- Notes: tsc clean. Both pure modules verified to have zero imports. Rule and fold read and confirmed against the plan: mean of last 5, probe samples + allowance, `<=` fits, no estimate -> local, no budget -> offload.

## Task 6 — The background monitor
- Status: completed
- Started: 2026-11-27 20:41:00
- Completed: 2026-11-28 12:17:36
- Notes: tsc clean. Sent back once: the AppState listener was registered before the config read resolved, so a running setInterval could keep the 10s default period for the whole session even after a different configured interval loaded. Also normalised double quotes (prettier has no config in app/ and must not be run there).

## Task 7 — Client plumbing
- Status: completed
- Started: 2026-11-28 12:17:36
- Completed: 2026-11-28 12:18:34
- Notes: tsc clean. `request()` exported from offloadClient so the record client reuses one timeout/abort implementation. A 2xx without a string id counts as not sent — correct, and it keeps the UI honest.

## Task 8 — Presentational components for the mockup
- Status: completed
- Started: 2026-11-28 12:18:34
- Completed: 2026-11-28 12:21:09
- Notes: tsc clean. 9 files; verified no hook imports, no hardcoded hex (all remaining hex is in the three spec-02 components Task 9 deletes), tokens-driven. ScanScreen still compiles against the old components as required.

## Task 9 — The scan flow and the rebuilt screen
- Status: completed
- Started: 2026-11-28 12:21:09
- Completed: 2026-11-28 12:26:03
- Notes: tsc clean; 3 spec-02 components deleted with no stale references. Flow verified by reading: getEstimate()+decideRoute synchronous before any inference; recordOffload only for a chosen completed offload (a counterfactual offload deliberately does not feed the monitor, so the toggle cannot change decisions); totalWaitedMs fixed before the counterfactual runs; budget_met from the actual wait; classify_request_id only from a chosen completed offload. Two deviations for the reviewer: the estimate card says "N recent measurements" where the mockup said "3 round trips + probe" (NetworkEstimate exposes no kind breakdown), and after a fallback the record's chosen_* result fields hold the local answer while chosen_path stays "offload" — commented in the code but not in the DB model docstring an analyst would read.

## Task 10 — Regression test run
- Status: completed
- Started: 2026-11-28 12:26:03
- Completed: 2026-11-28 12:28:47
- Notes: database ruff/mypy clean, 1 passed. server ruff/mypy clean, 43 passed. training ruff clean, 302 passed, mypy showing exactly the 9 known pre-existing ndarray errors in coco/. app tsc clean. 346 tests, none skipped. Nothing staged, so no commit for this task.
