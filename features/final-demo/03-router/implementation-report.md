# Scan: The Router — Implementation Report

**Feature:** Scan: The Router
**Feature directory:** `features/final-demo/03-router/`

A neutral record of what the plan produced. Judgement is the reviewer's job, in
`review.md`.

## Tasks

| # | Task | Outcome |
|---|---|---|
| 1 | `ScanRecord` model and migration 0006 | completed |
| 2 | `request_id` on the classify response | completed |
| 3 | The record endpoint | completed |
| 4 | Record endpoint integration test | completed |
| 5 | Phone-side config and the pure decision modules | completed |
| 6 | The background monitor | completed |
| 7 | Client plumbing | completed |
| 8 | Presentational components for the mockup | completed |
| 9 | The scan flow and the rebuilt screen | completed |
| 10 | Regression test run | completed |

No task was skipped.

## Files changed

Derived from `git diff --name-status main...HEAD`, excluding workflow artifacts
(`progress.md`, `learnings.md`, `implementation-report.md`, `review.md`).

### Added

| Path | Purpose |
|---|---|
| `database/migrations/versions/0006_create_scan_records_table.py` | Creates `scan_records`; **not applied** |
| `server/api/contracts/scans.py` | `ScanRecordRequest` / `ScanRecordResponse` |
| `server/api/services/scans/__init__.py` | Package marker |
| `server/api/services/scans/record.py` | `record_scan`, raises rather than swallowing |
| `server/api/controller/scans.py` | `POST /scans` |
| `server/tests/services/scans/__init__.py` | Package marker |
| `server/tests/services/scans/test_record.py` | Service unit tests |
| `server/tests/controller/test_scans.py` | Endpoint tests |
| `server/tests/test_integration_scans.py` | Postgres round-trip tests |
| `app/services/routerConfig.ts` | Probe interval, allowance, budget presets |
| `app/services/networkEstimate.ts` | Pure sample aggregation, age, staleness |
| `app/services/routingRule.ts` | Pure budget-only decision |
| `app/services/scanRecordClient.ts` | Posts one record to `/scans` |
| `app/hooks/useNetworkMonitor.ts` | Launch probe, interval probes, sample ingest |
| `app/theme/tokens.ts` | Light-mode iOS tokens from the mockup |
| `app/components/GroupedSection.tsx` | Section header / card / footer |
| `app/components/ListRow.tsx` | Row with inset hairline |
| `app/components/SegmentedControl.tsx` | Raised pill on a sunken track |
| `app/components/DecisionCard.tsx` | The decision and its numbers |
| `app/components/NetworkEstimateCard.tsx` | Estimate, age, sample count |
| `app/components/ResultSection.tsx` | One path's result, chosen or not-chosen |
| `app/components/VerdictCard.tsx` | Latency and accuracy verdicts |
| `app/components/SourcePicker.tsx` | Source tabs and sample list |
| `ui-mocks/final-demo-router.html` | Signed-off mockup, six states plus both treatments |

### Edited

| Path | Change |
|---|---|
| `database/common/models.py` | Added the `ScanRecord` model (33 columns) |
| `server/api/contracts/classification.py` | Added `request_id: str | None` |
| `server/api/services/classification/request_log.py` | Generates and returns the row id; `RequestLogger` returns `str | None` |
| `server/api/controller/classification.py` | Echoes `request_id` |
| `server/api/dependencies/providers.py` | Added `get_scan_recorder` |
| `server/api/core/app.py` | Registers the scans router |
| `server/tests/conftest.py` | Shared `app` fixture stubs the recorder |
| `server/tests/controller/test_classification.py` | Asserts `request_id` |
| `server/tests/services/classification/test_request_log.py` | Covers the returned id |
| `server/tests/test_integration_classify.py` | Asserts the response id matches the stored row |
| `app/services/offloadClient.ts` | Carries `request_id`; exports `request()` |
| `app/hooks/useScan.ts` | Rewritten: decide, run one path, fall back, counterfactual, record |
| `app/screens/ScanScreen.tsx` | Rebuilt to the mockup |

### Deleted

| Path | Reason |
|---|---|
| `app/components/PathResultCard.tsx` | Superseded by `ResultSection` |
| `app/components/ScanSummaryCard.tsx` | Superseded by `VerdictCard` |
| `app/components/SourceSelector.tsx` | Superseded by `SourcePicker` |

## Tests

`server/` holds every test this feature added or touched. `app/` has no test
runner — `npx tsc --noEmit` is its entire gate, by the user's explicit decision
recorded in the plan's Approach section.

### Unit

| File | Tests | Covers |
|---|---|---|
| `server/tests/services/scans/test_record.py` | 2 | A record writes one row and returns its id; a dropped table makes the failure propagate rather than be swallowed |
| `server/tests/controller/test_scans.py` | 6 | Valid body returns an id; the parsed record reaches the recorder; three missing required fields each give 422; a raising recorder gives 500 |
| `server/tests/services/classification/test_request_log.py` | 4 | The logger returns the stored row's id, and `None` on its swallowed-exception path |
| `server/tests/controller/test_classification.py` | 5 | The classify response carries `request_id` |

### Integration

| File | Tests | Covers |
|---|---|---|
| `server/tests/test_integration_scans.py` | 3 | Offload record with a `classify_request_id`; local record with no estimate; fallback record whose total waited exceeds the chosen latency — each round-tripped through an ephemeral Postgres database |
| `server/tests/test_integration_classify.py` | 2 | The response `request_id` matches the stored row; an unreachable database still answers with a null id |

All tests pass. The final regression run: `database` 1 passed with `ruff`/`mypy`
clean; `server` 43 passed with `ruff`/`mypy` clean; `training` 302 passed with
`ruff` clean and `mypy` reporting exactly the 9 known pre-existing `ndarray`
errors in `coco/`; `app` `tsc --noEmit` clean. 346 tests, none skipped.

## Commits

`main..HEAD` on `feature/final-demo-03-router`, 11 commits from `a01f796` to
`daeed62`: the spec, the plan, then one commit per task 1–9. Task 10 changed no
files, so it has no commit.

## Notable events

Two tasks were sent back once each before being accepted.

- **Task 3** shipped its service test against an in-memory SQLite database.
  `.claude/coding-guidelines.md` forbids SQLite, and `CLAUDE.md`'s scoped
  infrastructure exception exists so tests run against real Postgres instead of
  a SQLite stand-in. It was redone on the ephemeral `postgres_engine` fixture,
  with the table dropped for the failure case and `ProgrammingError` asserted
  rather than bare `Exception`. Two of its assertions had been passing only
  because of SQLite's own type coercion.
- **Task 6** registered its `AppState` listener before awaiting the router
  config, so a `setInterval` created in that window kept the default 10 s period
  for the rest of the session even after a different configured interval loaded.
  The listener now registers after the config settles. Its file was also the
  only one in `app/` using double quotes, from an unconfigured prettier run, and
  was normalised.

Task 3 also modified `server/tests/conftest.py`, which was not in its planned
file list. It was accepted: it adds a stub recorder override to the shared `app`
fixture so no test can write to a real database through `POST /scans`, mirroring
the guard already there for the classify logger.

## Outstanding, outside this plan

- **Migration 0006 has not been applied.** The user applies migrations. Until
  then `POST /scans` fails against a live server and the app reports records as
  not sent, which is the behaviour the spec requires.
- Nothing in this feature has run on a device. Every phone-side success
  criterion was verified statically or by reading the code.
