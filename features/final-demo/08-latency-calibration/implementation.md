# Latency Calibration — Implementation Plan

## Summary

The server hands out COCO test-split images one at a time. An app calibration
run downloads each one, waits 0–20 s at random, scans it with no budget and
with the other path on, and records it as a `calibration` scan. A training
command fits a linear round-trip model from those records (latest ping,
upload KB, idle time since the last request), reports it against the
"ping + 127 ms" baseline on a time-held-out 20%, and writes frozen
coefficients into the app's assets. The app predicts with that model, falls
back to a fixed probe estimate in which probes no longer evict real round
trips, and records the model's inputs and the estimator used on every scan.

## Approach & Key Decisions

- **Calibration is a photo source, not a new table.** `photo_source =
  'calibration'` and the COCO id goes in the existing `sample_image_id`; the
  ground-truth count goes in `known_objects`. Migration 0009 only adds four
  nullable columns: `ping_ms`, `idle_ms`, `estimator`, `estimator_model_id`.
  The user runs the migration (CLAUDE.md: never run migrations).
- **The server reads a manifest, not training code.** A training command
  writes `training/data/coco/calibration-manifest.json`: the eligible
  test-split images (640 px long side, upright, same filter as the bundled
  samples so their bytes ship untouched) in `split_images(…, SPLIT_SEED)`
  test order, each entry in the `samples.json` element shape. The server
  serves `GET /calibration/images/{index}` (the entry as JSON) and
  `GET /calibration/images/{index}/jpeg` (the bytes). A missing manifest is
  a 503 on these routes only; the server still starts. The user restarts
  the server once (CLAUDE.md: never start or stop it).
- **"Idle" is the time since any app request to the server:** health
  probes, detects, record posts and image downloads. It is tracked in
  `offloadClient.request`. Probes run every 10 s, so idle is capped near
  10 s in normal use, and calibration measures exactly that real-world
  behaviour. "Ping" is the latest successful health round trip.
- **The model is a committed JSON asset that is always present.** Metro
  cannot bundle a missing `require`, so `app/assets/models/round-trip-model.json`
  ships with a `null` model until the first fit. A null or invalid model
  means fallback. The prediction is `intercept + a·ping_ms + b·upload_kb +
  c·idle_s`, clamped to at least `ping_ms`. The fitted file's `fitted_at`
  is its id. The routing rule (`decideCascade`) and the threshold are
  untouched (project memory: the routing rule stays deterministic).
- **Fallback estimate:** the last 5 probes and the last 5 offloads are kept
  apart. If any offload is younger than 60 s, the estimate is the mean of
  those. Otherwise it is the mean of the probes plus the allowance. The run
  loop is a pure, dependency-injected service (`calibrationRun.ts`) tested
  in Jest. The hook and screen only wire it to the real clients.

## Out of Scope

Carried from the spec: re-tuning the threshold or changing the routing
rule; any non-linear model; fitting on the phone; background runs;
configurable order, wait range or run length; validation, camera or library
images for calibration; changing the evaluation session procedure. The
plan also leaves the existing probe interval and allowance settings
unchanged.

## Dependencies and Configuration

- App: `expo-keep-awake`, via `npx expo install expo-keep-awake`. It is a
  native module, so it needs a new build.
- DB: migration `0009_add_estimate_inputs_to_detection_scans.py`, run by
  the user.
- Server env, both optional:
  - `CALIBRATION_MANIFEST` (default `training/data/coco/calibration-manifest.json`)
  - `CALIBRATION_IMAGES_DIR` (default `training/data/coco/val2017`)
- New committed asset: `app/assets/models/round-trip-model.json`.

## Files Changed

| Path | Action | Purpose | Why |
|------|--------|---------|-----|
| `database/migrations/versions/0009_add_estimate_inputs_to_detection_scans.py` | add | 4 nullable columns | Record model inputs and estimator |
| `database/common/models.py` | edit | Same columns on `DetectionScan`; docstring notes `calibration` source | ORM matches schema |
| `database/tests/common/test_estimate_inputs_migration.py` | add | Upgrade/downgrade test | Migration bar |
| `server/api/contracts/detection_scans.py` | edit | Accept `calibration` source and the 4 fields | Phone sends them |
| `server/api/services/detection_scans/record.py` | edit | Persist the 4 fields | Same |
| `server/tests/controller/test_detection_scans.py`, `server/tests/test_integration_detection_scans.py` | edit | Cover new fields and source | Contract tests |
| `training/coco/cascade/calibration_manifest.py` | add | Write the test-split manifest | Server serves from it |
| `training/tests/coco/cascade/test_calibration_manifest.py` | add | Order, test-only, shape | Spec AC |
| `server/api/core/config.py` | edit | Manifest and images-dir settings | Env-driven paths |
| `server/api/services/calibration/__init__.py`, `server/api/services/calibration/manifest.py` | add | Load manifest, look up entries and bytes | Service layer |
| `server/api/contracts/calibration.py` | add | Entry response model | Contract |
| `server/api/controller/calibration.py` | add | The two GET routes | Endpoint |
| `server/api/dependencies/providers.py`, `server/api/core/app.py` | edit | Provider and router wiring | Wiring |
| `server/tests/controller/test_calibration.py`, `server/tests/services/calibration/test_manifest.py` | add | Routes and service | Tests |
| `app/services/offloadClient.ts` | edit | Track last request time; expose latest-ping hook point | Idle input |
| `app/services/roundTripModel.ts` | add | Parse/validate the model asset, predict | Estimator |
| `app/assets/models/round-trip-model.json` | add | Frozen model (null until fitted) | Shipped model |
| `app/services/networkEstimate.ts` | edit | Separate histories, freshness, model-or-fallback estimate | Estimator |
| `app/hooks/useNetworkMonitor.ts` | edit | Feed new estimate; `getEstimate(payloadBytes)` | Wiring |
| `app/tests/services/roundTripModel.test.ts`, `app/tests/services/networkEstimate.test.ts` | add | Estimator tests | Tests |
| `app/services/cascadeScan.ts`, `app/services/detectionScanRecord.ts`, `app/services/pickPhoto.ts` | edit | Estimate per payload; record ping, idle, estimator; `calibration` source | Records |
| `app/hooks/useDetectionScan.ts` | edit | Pass the new `getEstimate` | Wiring |
| `app/tests/services/cascadeScan.test.ts`, `app/tests/services/detectionScanRecord.test.ts` | edit | New fields | Tests |
| `app/services/explain.ts`, `app/services/sessionSummary.ts` | edit | Treat `calibration` like a sample where a source is switched on | Type exhaustiveness |
| `app/components/SettingsSheet.tsx` | edit | Network rows say which estimator; Calibration section | Mock card 1 |
| `app/services/calibrationClient.ts` | add | Fetch entry + JPEG to a cache file as a `ChosenPhoto` | Image download |
| `app/services/calibrationRun.ts` | add | Pure run loop | Testable loop |
| `app/tests/services/calibrationRun.test.ts` | add | Loop tests | Spec AC |
| `app/hooks/useCalibrationRun.ts` | add | Run state, stop, keep-awake | UI state |
| `app/components/CalibrationScreen.tsx` | add | Running / complete / stopped screens | Mock cards 2–4 |
| `app/screens/DetectScreen.tsx` | edit | Swap to calibration screen while a run exists | Mock |
| `app/package.json`, `app/package-lock.json` | edit | `expo-keep-awake` | Screen stays on |
| `training/analysis/latency/__init__.py`, `records.py`, `fit.py`, `report.py` | add | Fit command, findings, model asset | Fit |
| `training/tests/analysis/latency/__init__.py`, `test_records.py`, `test_fit.py`, `test_report.py` | add | Fit tests | Spec AC |
| `training/analysis/live/evaluate.py`, `metrics.py`, `report.py` | edit | Exclude calibration; separate calibration accuracy | Spec AC |
| `training/tests/analysis/live/test_evaluate.py`, `test_metrics.py`, `test_report.py` | edit | Same | Tests |

## Tasks

### Task 1 — Migration 0009 and model columns

- **Objective:** Add nullable `ping_ms` (float), `idle_ms` (float), `estimator` (string) and `estimator_model_id` (string) to `detection_scans`.
- **Files:**
  - `database/migrations/versions/0009_add_estimate_inputs_to_detection_scans.py`
  - `database/common/models.py`
  - `database/tests/common/test_estimate_inputs_migration.py`
- **Details:**
  - Follow `0008_create_detection_scans_table.py` and `test_detection_scan_migration.py`. Tests may create and drop a disposable DB (the CLAUDE.md exception).
  - Never run the migration on the real DB.
  - Update the `DetectionScan` docstring: `photo_source` may also be `calibration`, which uses `sample_image_id` for the COCO id and `known_objects` for the ground-truth count. Document the 4 new columns: `estimator` is `model`/`fallback`/null; null on rows recorded before 0009.
- **Success criteria:**
  - The migration test upgrades and downgrades cleanly.
  - The database test suite passes.

### Task 2 — Scan-record contract accepts calibration and estimate inputs

- **Objective:** The `/detection-scans` endpoint accepts `photo_source: "calibration"` and the four new optional fields, and stores them.
- **Files:**
  - `server/api/contracts/detection_scans.py`
  - `server/api/services/detection_scans/record.py`
  - `server/tests/controller/test_detection_scans.py`
  - `server/tests/test_integration_detection_scans.py`
- **Details:**
  - Fields:
    - `ping_ms: float | None`
    - `idle_ms: float | None`
    - `estimator: Literal["model","fallback"] | None`
    - `estimator_model_id: str | None`
  - All four default to None, so older phones still post.
- **Success criteria:**
  - A calibration record with all fields round-trips into the test DB.
  - A record without them still stores.
  - The server tests pass.

### Task 3 — Calibration manifest command

- **Objective:** `python -m coco.cascade.calibration_manifest` (run from `training/`) writes `training/data/coco/calibration-manifest.json`.
- **Files:**
  - `training/coco/cascade/calibration_manifest.py`
  - `training/tests/coco/cascade/test_calibration_manifest.py`
- **Details:**
  - Use `split_images(load_ground_truth(config.ANNOTATIONS_PATH), config.SPLIT_SEED)` and keep the **test** ids in their returned order.
  - Keep only files that pass the same 640-px upright check as `samples.py` (`eligible` / `_is_eligible_file`; import them rather than copy).
  - Each element comes from `samples.build_entry` (`file`, `image_id`, `width`, `height`, `ground_truth`).
  - Write `{"split_seed": …, "images": [...]}`.
  - Put the logic in a pure function `build_manifest(ground_truth, seed, is_eligible)` so tests use synthetic ground truth with no files.
  - Print the count written.
- **Success criteria:**
  - Tests show:
    - the output contains only test-split ids, never validation ids
    - the order is the `split_images` test order
    - ineligible images are dropped
    - two runs give identical output
  - The training tests pass.

### Task 4 — Server calibration image endpoints

- **Objective:** Add `GET /calibration/images/{index}` (manifest entry JSON plus `index` and `count`) and `GET /calibration/images/{index}/jpeg` (`image/jpeg` bytes).
- **Files:**
  - `server/api/core/config.py`
  - `server/api/services/calibration/__init__.py`
  - `server/api/services/calibration/manifest.py`
  - `server/api/contracts/calibration.py`
  - `server/api/controller/calibration.py`
  - `server/api/dependencies/providers.py`
  - `server/api/core/app.py`
  - `server/tests/controller/test_calibration.py`
  - `server/tests/services/calibration/test_manifest.py`
- **Details:**
  - Settings gains `calibration_manifest` and `calibration_images_dir` (env `CALIBRATION_MANIFEST` and `CALIBRATION_IMAGES_DIR`, repo-relative defaults in the "Dependencies" section).
  - Load the manifest lazily on first use and cache it. Do not touch startup: a missing manifest must not stop the server.
  - Errors:
    - missing or unreadable manifest, or a missing JPEG: 503, with a message naming the path and the command that creates it
    - index < 0 or ≥ count: 404, with the count in the message
  - Follow the existing controller, provider and test patterns (`create_app(load_resources=False)` with dependency overrides and a tmp manifest).
- **Success criteria:**
  - Tests cover:
    - entry JSON and bytes for a valid index
    - the same index returns the same image
    - 404 past the end
    - 503 with no manifest
    - other routes keep working with no manifest
  - The server tests pass.

### Task 5 — Round-trip model and reworked network estimate (app)

- **Objective:** The pure estimator: a model from the asset when valid, otherwise the fallback with separate probe and offload histories.
- **Files:**
  - `app/services/roundTripModel.ts`
  - `app/assets/models/round-trip-model.json`
  - `app/services/networkEstimate.ts`
  - `app/services/offloadClient.ts`
  - `app/hooks/useNetworkMonitor.ts`
  - `app/hooks/useDetectionScan.ts`
  - `app/services/cascadeScan.ts`
  - `app/tests/services/roundTripModel.test.ts`
  - `app/tests/services/networkEstimate.test.ts`
  - `app/tests/services/cascadeScan.test.ts`
- **Details:**
  - **Asset shape:**
    ```json
    {"version":1,"model":null|{"fitted_at":ISO,"intercept_ms":n,"ping_ms":n,"upload_kb":n,"idle_s":n,"fit_scans":n,"test_scans":n,"test":{...}}}
    ```
    Commit it with `"model": null`.
  - **`roundTripModel.ts`:**
    - `parseRoundTripModel(json)` returns the model, or null with a reason when invalid (non-finite numbers, missing fields).
    - `predictRoundTrip(model, {pingMs, uploadBytes, idleMs})` returns `intercept + ping·pingMs + upload_kb·(bytes/1000) + idle_s·(idleMs/1000)`, clamped to ≥ `pingMs`.
  - **`networkEstimate.ts`:**
    - Keep separate probe and offload histories, each capped at `MAX_SAMPLES = 5`, so probes never evict offloads.
    - Add `OFFLOAD_FRESH_MS = 60000`.
    - Fallback: the mean of offloads younger than `OFFLOAD_FRESH_MS` if any, otherwise the mean of probes + allowance, otherwise null.
    - The estimate takes `{payloadBytes, lastRequestAtMs, model}`.
    - When the model is valid and a probe exists (latest probe = ping), it predicts with the model: `estimator: 'model'`, `estimatorModelId: fitted_at`.
    - Otherwise it uses the fallback: `estimator: 'fallback'`, `estimatorModelId: null`.
    - `NetworkEstimate` gains `pingMs`, `idleMs` (null if no request yet), `estimator` and `estimatorModelId`, and keeps its existing fields with the same meaning.
  - **`offloadClient.ts`:** record `performance.now()` when any `request` is dispatched, and export `lastRequestAtMs()`.
  - **`useNetworkMonitor`:**
    - Loads the asset once via `require`.
    - `getEstimate(payloadBytes: number | null)`: null payload means Settings' reference size `REFERENCE_UPLOAD_BYTES = 200_000`, exported.
    - Exposes `modelStatus`: `fitted`, or `fallback` with a reason.
  - **`cascadeScan`:** call `getEstimate(prepared.byteCount)`. Do not change `decideCascade`.
- **Success criteria:**
  - Jest covers:
    - a model prediction matching hand arithmetic
    - clamping
    - an invalid or null model falls back
    - probes never evict a fresh offload
    - stale offloads are ignored
    - the estimator fields are set correctly
  - The whole Jest suite passes and `tsc` is clean.

### Task 6 — Record estimate inputs; calibration source; Settings Network rows

- **Objective:** Every scan record carries `ping_ms`, `idle_ms`, `estimator` and `estimator_model_id`. `PhotoSource` gains `'calibration'`. Settings shows which estimator is in use.
- **Files:**
  - `app/services/detectionScanRecord.ts`
  - `app/services/pickPhoto.ts`
  - `app/services/cascadeScan.ts`
  - `app/services/explain.ts`
  - `app/services/sessionSummary.ts`
  - `app/components/SettingsSheet.tsx`
  - `app/tests/services/detectionScanRecord.test.ts`
  - `app/tests/services/cascadeScan.test.ts`
- **Details:**
  - The outcome copies the four values from the estimate snapshot used for the decision.
  - A `calibration` photo has a non-null `sample` (its ground truth) and is scored like a sample wherever samples are scored. Explain and summary treat it like a sample.
  - Settings' Network section, per `ui-mocks/final-demo-calibration.html` card 1:
    - "Round trip estimate" for `REFERENCE_UPLOAD_BYTES`
    - "Based on": "Fitted model · N scans" or "Fallback · ping + 127 ms", keeping the current sample-count wording for the fallback
    - a footer that says the estimate is for a 200 KB photo
- **Success criteria:**
  - Record-builder tests show the four fields and a calibration source.
  - Jest passes and `tsc` is clean.

### Task 7 — Calibration client and pure run loop

- **Objective:** `calibrationClient.ts` fetches entry `i` and its JPEG into a cache file as a `ChosenPhoto` (`source: 'calibration'`, `sample` built from the entry, as `cocoSamples.ts` builds `CocoSample`). `calibrationRun.ts` is the loop.
- **Files:**
  - `app/services/calibrationClient.ts`
  - `app/services/calibrationRun.ts`
  - `app/tests/services/calibrationRun.test.ts`
- **Details:**
  - Use `offloadClient.request` for both GETs, so they count as requests for idle time.
  - `runCalibration(length, deps)`. Its dependencies:
    - `fetchImage(index)` returns `ClientResult<ChosenPhoto>`
    - `wait(ms, signal)`
    - `random()`
    - `scan(photo)` runs `startScan` with `{budgetMs: null, recordOtherPath: true}` and returns the outcome, or a failure
    - `isStopped()`
    - `onProgress(state)`
  - For each `index` in `0..length-1`: fetch, then wait `random()*20000` ms with a countdown in progress, then scan.
  - A failed fetch, a failed scan, or a scan whose outcome has no server round trip counts as failed. Three failures in a row end the run as `stopped_failures`, with the last reason.
  - A stop request ends it as `stopped_user` at the next step boundary, including mid-wait.
  - Progress state: `done`, `length`, `recorded`, `failed`, `step` (`downloading`/`waiting`/`scanning`), `waitLeftMs`, the last outcome's predicted and measured round trip, ping, payload, idle, and found counts, plus `startedAt` and `endedAt` wall-clock times.
  - The loop never touches the budget, other-path or server settings.
- **Success criteria:**
  - Jest with fake deps shows:
    - the order fetch → wait → scan
    - the wait is in [0, 20000]
    - three consecutive failures stop the run, while non-consecutive failures do not
    - stop mid-wait ends the run
    - the counts are right
  - The suite passes and `tsc` is clean.

### Task 8 — Calibration UI and wiring

- **Objective:** Settings' Calibration section starts a run, and while a run exists `CalibrationScreen` replaces the camera, matching `ui-mocks/final-demo-calibration.html` cards 1–4.
- **Files:**
  - `app/hooks/useCalibrationRun.ts`
  - `app/components/CalibrationScreen.tsx`
  - `app/components/SettingsSheet.tsx`
  - `app/screens/DetectScreen.tsx`
  - `app/package.json`
  - `app/package-lock.json`
- **Details:**
  - Run `npx expo install expo-keep-awake` in `app/`.
  - The hook wraps `runCalibration` with the real deps: `useDetectionScan`'s `startScan`, whose outcome the hook reads from state or a returned promise. Do whatever is least invasive, but the scan must be recorded through the existing `recordCompletedScan` path.
  - It activates keep-awake while running and deactivates it at the end.
  - The Settings segmented control offers 100/300/500 (default 300), plus a "Start calibration run" row. Starting closes the sheet.
  - Screens:
    - running: large title, Stop, an "N of length" hero, a progress bar, a step row with a countdown, "Last scan" and "This run" groups
    - complete or stopped: the outcome title, counts, start and end times, Done
  - Use the existing `GroupedSection`/`ListRow`/theme components.
- **Success criteria:**
  - `tsc` is clean, Jest passes, and `npx expo export --platform android` succeeds.

### Task 9 — Fit command

- **Objective:** `python -m analysis.latency.fit` (from `training/`) fits the round-trip model on calibration scans and writes the app asset and findings.
- **Files:**
  - `training/analysis/latency/__init__.py`
  - `training/analysis/latency/records.py`
  - `training/analysis/latency/fit.py`
  - `training/analysis/latency/report.py`
  - `training/tests/analysis/latency/__init__.py`
  - `training/tests/analysis/latency/test_records.py`
  - `training/tests/analysis/latency/test_fit.py`
  - `training/tests/analysis/latency/test_report.py`
- **Details:**
  - **`records.py`:** read-only, like `analysis/live/records.py`. It reads `photo_source='calibration'` rows with non-null `server_round_trip_ms`, `ping_ms` and `idle_ms`, ordered by `recorded_at, id`.
  - **`fit.py`:**
    - Split the earliest 80% (floor) to fit and the rest to test.
    - Least squares (`numpy.linalg.lstsq`) on `[1, ping_ms, payload_bytes/1000, idle_ms/1000]`.
    - On the test part, compute the median and p90 absolute error and the mean signed error (predicted − measured) for the model and for the baseline `ping_ms + 127`.
    - Fewer than 30 usable rows: print the count, write nothing, exit non-zero.
  - **Outputs:**
    - Write `app/assets/models/round-trip-model.json` (the Task 5 shape, `fitted_at` = the newest fit row's `recorded_at` so reruns are identical).
    - Write `findings/latency-model.md`: coefficients, counts, the error table and calibration-run time range.
    - Write `findings/latency-model-test.png`: predicted vs measured, model and baseline, with a y = x line. Follow the dataviz conventions of `analysis/live/figures.py`.
  - **Flags:** `--out-model PATH`, `--findings-dir PATH`.
- **Success criteria:**
  - Tests:
    - recover known coefficients from synthetic data
    - check the split boundary
    - check that the < 30 refusal writes nothing
    - check that two runs give identical JSON
    - check that the asset parses under the Task 5 schema (same keys)
  - The training tests pass.

### Task 10 — Live evaluation excludes calibration scans

- **Objective:** The spec 07 analysis drops calibration rows from every result except a new, separate calibration accuracy result.
- **Files:**
  - `training/analysis/live/evaluate.py`
  - `training/analysis/live/metrics.py`
  - `training/analysis/live/report.py`
  - `training/tests/analysis/live/test_evaluate.py`
  - `training/tests/analysis/live/test_metrics.py`
  - `training/tests/analysis/live/test_report.py`
- **Details:**
  - Split calibration rows out right after reading, before window labelling. They are never labelled or counted as excluded-unlabelled.
  - Calibration accuracy: phone vs server objects found out of known objects, over rows with a server run and `known_objects > 0`, with a bootstrap 95% CI like the existing accuracy-cost metric. Reported as its own section; "no data" when empty.
- **Success criteria:**
  - Tests show calibration rows never affect the path, latency, budget, compute or prediction results, and that the new section reports them.
  - The training tests pass.

### Task 11 — Regression test run

- **Objective:** Run every test that exercises code added or modified in this plan, and confirm all pass.
- **Files:** none changed
- **Success criteria:**
  - All of these pass:
    - the database tests
    - the server tests
    - the training tests
    - app Jest
    - `tsc`
    - `npx expo export --platform android`
