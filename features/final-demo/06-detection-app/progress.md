# Progress — 06 detection app

## Task 1 — Test-set figure in `detection.json`
- Status: completed
- Started: 2026-12-06 20:13:38
- Completed: 2026-12-06 20:14:49
- Notes: 62 cascade tests pass; mypy 9 pre-existing.

## Task 2 — Samples: 640 long side, upright
- Status: completed
- Started: 2026-12-06 20:14:49
- Completed: 2026-12-06 20:15:22
- Notes: 10 sample tests pass.

## Task 3 — Parity fixture generator
- Status: completed
- Started: 2026-12-06 20:15:22
- Completed: 2026-12-06 20:16:56
- Notes: 73 cascade tests pass.

## Task 4 — Run the data steps (needs Postgres)
- Status: completed
- Started: 2026-12-06 20:17:03
- Completed: 2026-12-06 20:18:23
- Notes: evaluate/samples/fixtures run on live DB; threshold unchanged; 21 of 24 samples changed (random draw over the 2014 eligible photos), 12/12 split.

## Task 5 — `detection_scans` model and migration 0008
- Status: completed
- Started: 2026-12-06 20:18:23
- Completed: 2026-12-06 20:19:35
- Notes: 4 database tests pass; migration not applied.

## Task 6 — `POST /detection-scans`
- Status: completed
- Started: 2026-12-06 20:19:35
- Completed: 2026-12-06 20:20:46
- Notes: 76 server tests pass.

## Task 7 — Server integration test
- Status: completed
- Started: 2026-12-06 20:20:46
- Completed: 2026-12-06 20:21:32
- Notes: 79 server tests pass.

## Task 8 — App test runner, config and cascade rule
- Status: completed
- Started: 2026-12-06 20:21:32
- Completed: 2026-12-06 20:23:01
- Notes: 15 jest tests pass; tsc clean. tsconfig.json also edited (types: [jest]) — TS 6 defaults types to empty.

## Task 9 — Letterbox, postprocess and sample accuracy
- Status: completed
- Started: 2026-12-06 20:23:01
- Completed: 2026-12-06 20:24:46
- Notes: 94 jest tests pass; all 24 fixtures match.

## Task 10 — Session summary and the scan record
- Status: completed
- Started: 2026-12-06 20:24:46
- Completed: 2026-12-06 20:26:22
- Notes: 107 jest tests pass.

## Task 11 — Native phone path and sources
- Status: completed
- Started: 2026-12-06 20:26:22
- Completed: 2026-12-06 20:32:28
- Notes: tsc clean, 107 tests pass; native code not yet run on device. Bridge: ChosenPhoto keeps trueSpecies and services/samples.ts passes sample:null until task 13.

## Task 12 — Scan orchestration and its integration test
- Status: completed
- Started: 2026-12-06 20:32:28
- Completed: 2026-12-06 20:34:44
- Notes: 124 jest tests pass (17 cascadeScan).

## Task 13 — The detection app UI, and removing the bird app
- Status: completed
- Started: 2026-12-06 20:34:44
- Completed: 2026-12-06 20:43:23
- Notes: 139 jest tests pass; tsc clean; expo export bundles. Extra supporting files beyond the plan: SheetFrame, FrozenFrame, StageGlyph, resultSummary.ts, usePhotoCapture, useServerSettings, useSampleUris; new dep react-native-safe-area-context. Not yet run on device.

## Task 14 — Regression test run
- Status: completed
- Started: 2026-12-06 20:43:23
- Completed: 2026-12-06 21:57:13
- Notes: First run failed: task 13 deleted cub200-species.json, which /classify loaded at startup. User then said all bird code can go; removed /classify, /scans, training/birds and their tests (DB tables and migrations kept). Re-run: app 139 Jest + tsc clean; database 4 passed, mypy clean; server 39 passed, ruff + mypy clean; training 256 passed, ruff clean, mypy 9 pre-existing errors.

