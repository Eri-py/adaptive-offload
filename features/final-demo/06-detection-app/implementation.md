# The Detection App — Implementation Plan

## Summary

Replace the bird research app with a camera-first object detector. Each scan
runs YOLOv8n on the phone first and escalates to YOLOv8x on `/detect` only when
the phone is unsure and the predicted round trip fits the budget left after the
phone ran. Each result can explain its own routing and cost, and a session
summary adds the scans up. Every scan is recorded to a new `detection_scans`
table through a new `POST /detection-scans` endpoint, so ordinary use becomes
the real-phone, real-network evaluation that spec 07 analyses.

## Approach & Key Decisions

- **Every photo is 640 on its long side, so the phone letterbox only pads.**
  The 7 bundled samples smaller than 640 are replaced: spec 05's samples step
  now draws only test photos whose long side is 640 and that carry no EXIF
  rotation (user decision, 2026-12-06). Samples are then sent byte for byte
  with no conflict. Camera and library photos are re-encoded to a 640 long side
  by `expo-image-manipulator`, which also writes upright pixels with no
  orientation tag (deferred review finding N4). The phone path rejects any
  image whose long side isn't `input_size` rather than resizing it, so the
  letterbox gain is always 1. With no resampling step there is nothing to keep
  in parity with OpenCV.
- **Native decode is `@shopify/react-native-skia`; the camera is
  `expo-camera`.** Skia decodes the JPEG in C++ and `readPixels` returns RGBA,
  so no pure-JS decoder runs on the phone path and `jpeg-js` is removed. A
  single JS loop then pads and converts the pixels to the NCHW float tensor.
  `phone_decode_ms` is defined as native decode plus tensor build: everything
  between the prepared bytes and `model.run`. Both packages are native, so the
  user needs a new dev build and a new `preview` build.
- **The orchestration is plain TypeScript, testable without a phone.**
  `cascadeRule.ts` is the pure routing decision. `cascadeScan.ts` runs one scan
  with every dependency injected: phone run, server run, estimate and clock.
  `postprocess.ts`, `letterbox.ts`, `sampleAccuracy.ts`, `sessionSummary.ts` and
  `detectionScanRecord.ts` are pure as well. Hooks and components only wire and
  draw, per `.claude/coding-guidelines.md`, which keeps non-presentational
  logic out of components. Jest with the `jest-expo` preset runs every
  research-critical piece.
- **Postprocess parity is tested against fixtures generated in Python, not
  copied by hand.** A new step, `python -m coco.cascade.fixtures`, runs the
  committed `yolov8n.tflite` on each bundled sample through spec 05's
  `pipeline.letterbox`. It writes the sparse raw head output, the letterbox
  pads, the reference detections from `pipeline.postprocess`, and the
  found-of-known count from `score_accuracy` to `app/tests/fixtures/`. Only
  columns whose best class score exceeds `conf_threshold` are stored, because
  ultralytics' NMS discards every other column at its first step. The JS tests
  rebuild the full tensor with zeros elsewhere.
- **Budget accounting.** "Phone time" is decode + model + postprocess.
  Preparing the photo is recorded but sits outside the budget, as spec 03's
  `total_waited_ms` did. The rule:
  - The phone answers if `score >= threshold`.
  - With no budget, an unsure scan escalates, even with no estimate.
  - With no estimate, the phone answer is kept.
  - Otherwise the scan escalates if `predicted <= budget - phoneMs`. A negative
    remainder never fits.

  `budget_met` is true whenever no budget is set, matching spec 03.
- **One record per scan, in a new table and on a new endpoint, posted after the
  answer is shown.** `scan_records`, `/scans` and `/detect` are left unchanged.
  The phone always runs, so `phone_*` columns are always present. `server_*`
  columns describe whichever server run happened: the escalation, or the
  other-path run when the server was skipped. `other_path_recorded` says which.
  An escalated scan has no other path left to run. Migration 0008 is authored
  here and applied by the user (`CLAUDE.md`, Infrastructure).
- **The test-set figure reaches the app through `detection.json`.** Spec 05's
  `evaluate` step gains a writer that stores the accuracy given up, with its
  CI, under `cascade.test`. Re-tuning rewrites the whole `cascade` block, so a
  new threshold drops a stale test figure. The app reads the value from the
  JSON and fails loudly if it's missing; it never hard-codes a figure.

## Out of Scope

From the spec:

- continuous or video detection, and tracking
- changes to `/detect`, `/classify`, the models or the frozen threshold
- persisting the session summary
- analysing the records and producing report figures (spec 07)
- Android
- quantising the phone model

This plan also defers:

- re-tuning anything after the sample swap (the threshold stays frozen)
- in-app editing of the probe settings beyond what exists today
- deleting the unmerged spec 04 branch or closing PR #22 (the user's call)

## Dependencies and Configuration

- **App packages** (installed with `npx expo install` so the versions match SDK
  57): `expo-camera`, `@shopify/react-native-skia`. Dev dependencies: `jest`,
  `jest-expo`, `@types/jest`. Removed: `jpeg-js`.
- **`app/package.json`:** a `"test": "jest"` script, plus a `jest` block with
  `preset: "jest-expo"` and `testMatch: ["<rootDir>/tests/**/*.test.ts"]`.
- **`app/app.json`:**
  - add the `expo-camera` plugin with a camera permission string about
    detecting objects
  - reword the `expo-image-picker` photos string
  - set `userInterfaceStyle` to `"automatic"`
  - keep the `slug`, because the EAS project id is tied to it
- **`app/assets/models/detection.json`:** new `cascade.test` block, written by
  `coco.cascade.evaluate`.
- **Migration `0008_create_detection_scans_table.py`:** authored here, applied
  by the user.
- **Builds:** the user makes a new dev build and a new `preview` build, because
  of the new native modules.
- **Data steps:** Postgres must be running for task 4's `evaluate` and
  `samples` runs. The user starts it, and the COCO val2017 images and
  annotations must be under `training/data/coco/`.

## Files Changed

| Path | Action | Purpose | Why |
|------|--------|---------|-----|
| `training/coco/cascade/detection_config.py` | edit | Read and write the optional `cascade.test` block | Test figure reaches the app as committed data |
| `training/coco/cascade/evaluate.py` | edit | Write the test report into `detection.json` | Spec: written by spec 05's evaluation step |
| `training/coco/cascade/samples.py` | edit | Draw only photos with a 640 long side and no EXIF rotation | User decision: replace the 7 small samples |
| `training/coco/cascade/fixtures.py` | add | Generate the app's postprocess and letterbox parity fixtures | Fixtures come from the reference pipeline |
| `training/tests/coco/cascade/test_detection_config.py` | edit | Cover the `test` block round trip | |
| `training/tests/coco/cascade/test_evaluate.py` | edit | Cover the report write | |
| `training/tests/coco/cascade/test_samples.py` | edit | Cover the size and orientation filter | |
| `training/tests/coco/cascade/test_fixtures.py` | add | Cover sparsify and entry building | |
| `app/assets/models/detection.json` | edit (generated) | Gains `cascade.test` | |
| `app/assets/coco-samples/*` | edit (generated) | 24 samples, all with a 640 long side | |
| `app/tests/fixtures/detection-reference.json` | add (generated) | Parity fixtures | |
| `findings/detection-cascade.md` | edit | Note the sample criterion and the `cascade.test` block | Findings record how samples were picked |
| `database/common/models.py` | edit | Add the `DetectionScan` model | New table, spec 03's table untouched |
| `database/migrations/versions/0008_create_detection_scans_table.py` | add | Create `detection_scans` | |
| `database/tests/common/test_detection_scan_migration.py` | add | Migration matches the model | Same guard as 0007 |
| `server/api/contracts/detection_scans.py` | add | `DetectionScanRequest`/`Response` | |
| `server/api/services/detection_scans/__init__.py` | add | Package | |
| `server/api/services/detection_scans/record.py` | add | Insert one row; raises on failure | Mirrors `services/scans/record.py` |
| `server/api/controller/detection_scans.py` | add | `POST /detection-scans` | |
| `server/api/dependencies/providers.py` | edit | `get_detection_scan_recorder` | Tests override it |
| `server/api/core/app.py` | edit | Include the router | |
| `server/tests/conftest.py` | edit | Stub the new recorder | Unit tests never touch a DB |
| `server/tests/controller/test_detection_scans.py` | add | Validation and response shape | |
| `server/tests/services/detection_scans/__init__.py`, `test_record.py` | add | Writer against an ephemeral DB | |
| `server/tests/test_integration_detection_scans.py` | add | POST lands in Postgres intact | |
| `app/package.json`, `app/package-lock.json` | edit | Dependencies and Jest | |
| `app/app.json` | edit | Camera plugin, permissions, automatic appearance | |
| `app/README.md` | edit | Describe the detection app, tests and builds | |
| `app/services/detectionConfig.ts` | add | Typed, validated view of `detection.json` | Single source for thresholds and figures |
| `app/services/cascadeRule.ts` | add | Pure routing decision | Spec: deterministic, tested |
| `app/services/letterbox.ts` | add | Pad math and RGBA-to-NCHW tensor | |
| `app/services/postprocess.ts` | add | Candidate filter, class-aware NMS, box mapping, image score | |
| `app/services/sampleAccuracy.ts` | add | Found-of-known (same class, IoU ≥ 0.5) | Port of `score_accuracy` |
| `app/services/sessionSummary.ts` | add | Pure session aggregation | |
| `app/services/detectionScanRecord.ts` | add | Record type and pure builder | |
| `app/services/detectionScanClient.ts` | add | POST the record; never throws | |
| `app/services/cascadeScan.ts` | add | One scan's orchestration, with dependencies injected | Integration-testable |
| `app/services/preparePhoto.ts` | add | Long side 640; samples byte for byte | Replaces `prepareImage.ts` |
| `app/services/decodeImage.ts` | add | Skia JPEG decode to RGBA | No JS decoder |
| `app/services/localDetector.ts` | add | Load, warm up and run YOLOv8n with timings | Replaces `localInference.ts` |
| `app/services/offloadClient.ts` | edit | Replace `classifyImage` with `detectImage` | |
| `app/services/cocoSamples.ts` | add | The bundled samples and their ground truth | Replaces `samples.ts` |
| `app/services/pickPhoto.ts` | edit | Library only; `ChosenPhoto` carries an optional sample | The camera is now the viewfinder |
| `app/services/budgetSetting.ts` | add | Persist the budget (default 200) | Spec: persists |
| `app/hooks/useDetectionScan.ts` | add | Wraps `cascadeScan` with state, then posts the record | Replaces `useScan.ts` |
| `app/hooks/useSession.ts` | add | Holds the session's scans; reset | |
| `app/hooks/useBudget.ts` | add | Load and save the budget | |
| `app/theme/tokens.ts` | edit | Light and dark sets plus the camera palette | Sheets follow appearance |
| `app/theme/useTheme.ts` | add | Picks the set from `useColorScheme` | |
| `app/screens/DetectScreen.tsx` | add | Viewfinder, frozen result, sheets | Mockup cards 1, 2, 5 |
| `app/components/CameraPermissionNotice.tsx` | add | Denied state with a Settings link | |
| `app/components/ShutterButton.tsx` | add | | Card 1 |
| `app/components/LibraryTile.tsx` | add | | Card 1 |
| `app/components/SessionCapsule.tsx` | add | | Card 1 |
| `app/components/DetectionBoxes.tsx` | add | Boxes and labels over the frozen frame | Card 2 |
| `app/components/RouteChip.tsx` | add | Green, blue and orange states | Cards 2, 5 |
| `app/components/ResultPanel.tsx` | add | Counts by class, "How did it get this?", Done | Cards 2, 5 |
| `app/components/SourceTag.tsx` | add | Live estimate / measured / sample / test set / camera label | Cards 3, 4, 9 |
| `app/components/ExplainerSheet.tsx` | add | Decision, what ran, saved, cost | Cards 3, 4, 9, 10 |
| `app/components/SessionSummarySheet.tsx` | add | | Card 6 |
| `app/components/PhotoSourceSheet.tsx` | add | Samples grid and Library | Card 7 |
| `app/components/SettingsSheet.tsx` | add | Budget, estimate, server, probe settings, other path | Card 8 |
| `app/services/explain.ts` | add | Pure: scan outcome to sentence, rows and source labels | Keeps the copy logic out of components |
| `app/App.tsx` | edit | Render `DetectScreen` | |
| `app/tests/services/*.test.ts` | add | Jest suites (see tasks) | |
| `app/screens/ScanScreen.tsx`; `app/components/{DecisionCard,NetworkEstimateCard,ResultSection,SourcePicker,VerdictCard}.tsx`; `app/hooks/useScan.ts`; `app/services/{localInference,prepareImage,routingRule,samples,scanRecordClient}.ts`; `app/types/jpeg-js.d.ts`; `app/assets/birds/`; `app/assets/models/{small.tflite,cub200-species.json}` | delete | Bird research app | Spec: nothing of it remains |

## Tasks

### Task 1 — Test-set figure in `detection.json`

- **Objective:** Make `coco.cascade.evaluate` write its accuracy-given-up figure into `detection.json`.
- **Files:** `training/coco/cascade/detection_config.py`, `training/coco/cascade/evaluate.py`, `training/tests/coco/cascade/test_detection_config.py`, `training/tests/coco/cascade/test_evaluate.py`.
- **Details:**
  - Add `CascadeTest(accuracy_given_up, ci_low, ci_high, calls_avoided_share, n_images)`.
  - Add an optional `CascadeBlock.test` field, defaulting to `None`. `read` parses it when present.
  - Add `write_cascade_test(path, test)`. It sets `document["cascade"]["test"]` and raises if there is no `cascade` block.
  - `write_cascade` already replaces the whole block, so re-tuning drops a stale test. Leave that behaviour as it is.
  - `evaluate.main()` calls `write_cascade_test` with `report.given_up` and the calls-avoided share, after printing.
  - Don't run `main()` here; task 4 does.
- **Success criteria:**
  - A round-trip test shows the test block survives `read`.
  - A test shows `write_cascade_test` keeps the threshold and settings and raises without a cascade block.
  - A test shows `write_cascade` drops an existing `test`.
  - `cd training && ruff check . && mypy .` shows no new errors (9 pre-existing allowed), and `pytest tests/coco/cascade` passes.

### Task 2 — Samples: 640 long side, upright

- **Objective:** Make `coco.cascade.samples` draw only test photos whose long side is `config.INPUT_SIZE` and whose EXIF orientation is absent or 1.
- **Files:** `training/coco/cascade/samples.py`, `training/tests/coco/cascade/test_samples.py`.
- **Details:**
  - Add a pure `eligible(width, height, orientation) -> bool`.
  - In `main()`, read each test image's size and EXIF orientation (tag 274) with PIL headers.
  - Filter the ids before `select_samples`, and print how many were eligible.
  - The selection still sees only ids and phone scores, never accuracy. Update the module docstring to say so and to state the new criterion.
- **Success criteria:**
  - Unit tests cover `eligible`: 640×428 yes, 500×375 no, 612×612 no, 640×480 with orientation 6 no.
  - `pytest tests/coco/cascade/test_samples.py` passes.

### Task 3 — Parity fixture generator

- **Objective:** Add `python -m coco.cascade.fixtures`, which writes `app/tests/fixtures/detection-reference.json` from the bundled samples.
- **Files:** `training/coco/cascade/fixtures.py`, `training/tests/coco/cascade/test_fixtures.py`.
- **Details:**
  - For each entry in `app/assets/coco-samples/samples.json`:
    1. Decode the JPEG with PIL to RGB, as `predictions.py` does.
    2. Run `pipeline.letterbox`, then the committed TFLite through `litert_torch`, the same way as `predictions._phone_runner`. That gives a raw `(1, 84, 8400)` output.
    3. Compute `pipeline.postprocess` on the full raw output, then `pipeline.image_score`.
    4. Score found-of-known with `coco.datagen.simulate.inference.score_accuracy`. Also emit the matched count and the ground-truth count.
  - Each entry holds:
    - `file`, `width` and `height`
    - `ratio_pad`, plus the four integer pads LetterBox used (top, bottom, left, right). Read `ultralytics.data.augment.LetterBox` in the installed ultralytics 8.4.82 for the exact rounding.
    - `columns`: a list of `{index, values[84]}` for each anchor whose max class score is > `CONF_THRESHOLD`, rounded to float32
    - `detections`: class index, name, confidence and box
    - `image_score`, `found` and `known`
  - Add a pure `sparsify(raw, conf) -> list[dict]` and assert that the postprocess of the densified sparse tensor equals the full one, so the fixture is self-consistent.
  - The JSON has sorted keys and no timestamps.
  - No Postgres is needed.
- **Success criteria:**
  - `test_fixtures.py` covers `sparsify` (keeps only columns above the floor, round-trips) and entry shape, using a synthetic raw tensor and no model.
  - Ruff, mypy and pytest are clean, as in task 1.

### Task 4 — Run the data steps (needs Postgres)

- **Objective:** Regenerate `detection.json`'s test block, the bundled samples and the parity fixtures.
- **Files:** `app/assets/models/detection.json`, `app/assets/coco-samples/*`, `app/tests/fixtures/detection-reference.json`, `findings/detection-cascade.md`.
- **Details:**
  - Check Postgres is reachable. If it isn't, stop and ask the user to start it (`CLAUDE.md`, Infrastructure). Never start it yourself.
  - Run, from `training/`:
    1. `python -m coco.cascade.evaluate`
    2. `python -m coco.cascade.samples`
    3. `python -m coco.cascade.fixtures` (it reads the new samples)
  - The threshold must be unchanged. Diff `detection.json` and confirm only `cascade.test` was added.
  - In `findings/detection-cascade.md`, add a short note on the sample criterion (a 640 long side and no EXIF rotation, so the phone letterbox only pads) and on where the app's test figure comes from.
- **Success criteria:**
  - `detection.json` has `cascade.test`, and its `accuracy_given_up` equals the findings figure (0.0089).
  - `samples.json` has 24 entries, all with `max(width, height) == 640`, and half score at or above the threshold.
  - The fixtures file exists, with one entry per sample.
  - `pytest tests/coco/cascade` still passes, including `test_detection_config_sync.py`.

### Task 5 — `detection_scans` model and migration 0008

- **Objective:** Add the shared table model and its migration, without applying it.
- **Files:** `database/common/models.py`, `database/migrations/versions/0008_create_detection_scans_table.py`, `database/tests/common/test_detection_scan_migration.py`.
- **Details:** Add `DetectionScan` (`__tablename__ = "detection_scans"`), with a docstring defining each group. The columns:

  | Group | Columns |
  |---|---|
  | Row | `id` (str PK, uuid default), `recorded_at` (tz datetime, default now) |
  | Photo | `photo_source` (str: sample/camera/library), `sample_image_id` (int, null), `image_width`, `image_height`, `payload_bytes` (int) |
  | Decision | `image_score` (float), `threshold` (float), `budget_ms` (null = none), `phone_ms` (decode + model + postprocess), `remaining_budget_ms` (null when no budget), `predicted_round_trip_ms` (null = no estimate), `estimate_age_ms` (null), `estimate_samples`, `estimate_offload_samples`, `estimate_probe_samples` (int), `probe_allowance_ms` (float) |
  | Outcome | `path` (str: phone/server/phone_kept), `reason` (str: confident/fits/no_budget/over_budget/no_estimate/server_failed), `escalation_failed` (bool), `failure_kind` (str, null), `failure_message` (str, null) |
  | Phone timings | `phone_prepare_ms`, `phone_decode_ms`, `phone_model_ms`, `phone_postprocess_ms` |
  | Server | `server_round_trip_ms`, `server_compute_ms`, `server_request_id` (all null when the server didn't run) |
  | Totals | `total_wait_ms` (phone start to answer), `budget_met` (bool; true when no budget) |
  | Per run | `phone_detections` (int), `phone_found` (int, null), `server_detections` (int, null), `server_image_score` (float, null), `server_found` (int, null), `known_objects` (int, null; samples only) |
  | Other path | `other_path_recorded` (bool; true when `server_*` describes a counterfactual run), `other_path_failure` (str, null) |

  - Write the migration to match exactly, with `down_revision="0007"`.
  - Copy the guard test pattern from `test_detection_migration.py`.
  - Don't run Alembic (`CLAUDE.md`).
- **Success criteria:**
  - The migration guard passes.
  - `cd database && ruff check . && mypy . && pytest` passes.

### Task 6 — `POST /detection-scans`

- **Objective:** Accept and store one detection scan record.
- **Files:**
  - `server/api/contracts/detection_scans.py`
  - `server/api/services/detection_scans/__init__.py` and `record.py`
  - `server/api/controller/detection_scans.py`
  - `server/api/dependencies/providers.py`
  - `server/api/core/app.py`
  - `server/tests/conftest.py`
  - `server/tests/controller/test_detection_scans.py`
  - `server/tests/services/detection_scans/__init__.py` and `test_record.py`
- **Details:**
  - Mirror `/scans` exactly. The contract has every task 5 column except `id` and `recorded_at`, with `Literal` types for `photo_source`, `path` and `reason`.
  - The service inserts a row and raises on failure (the endpoint's only job is to persist).
  - Add `get_detection_scan_recorder` and stub it in the shared `app` fixture.
  - The response is `{id}`.
- **Success criteria:**
  - Controller tests: a valid body gets 200 and an id; a bad `path` or a missing field gets 422.
  - The service test inserts into an ephemeral DB through `postgres_engine`.
  - `cd server && ruff check . && mypy . && pytest` passes.

### Task 7 — Server integration test

- **Objective:** Show that a posted record lands in Postgres with every field intact.
- **Files:** `server/tests/test_integration_detection_scans.py`.
- **Details:** Follow `test_integration_scans.py`. Cover three payloads: an escalated sample scan, a phone_kept/over_budget camera scan with no `server_*` fields, and a phone scan with `other_path_recorded`.
- **Success criteria:** Each stored row equals its payload, field by field.

### Task 8 — App test runner, config and cascade rule

- **Objective:** Add Jest, the typed config and the routing rule.
- **Files:**
  - `app/package.json` and `app/package-lock.json`
  - `app/services/detectionConfig.ts`
  - `app/services/cascadeRule.ts`
  - `app/tests/services/detectionConfig.test.ts`
  - `app/tests/services/cascadeRule.test.ts`
- **Details:**
  - Install `jest`, `jest-expo` and `@types/jest`, and add the Jest config and script listed under Dependencies.
  - `detectionConfig.ts` imports `assets/models/detection.json` and validates it at module load. It throws if `cascade.threshold` or `cascade.test` is missing. It exports `inputSize`, `padValue`, `confThreshold`, `iouThreshold`, `maxDetections`, `classNames`, `threshold`, `phoneGflops` and `serverGflops` (keys `yolov8n` and `yolov8x`), and `testAccuracyGivenUp` with its CI.
  - `cascadeRule.ts` exports:
    ```ts
    decideCascade({ imageScore, threshold, budgetMs, phoneMs, predictedRoundTripMs }):
      { action: 'answer' | 'escalate' | 'keep'; reason: 'confident' | 'fits' | 'no_budget' | 'over_budget' | 'no_estimate'; remainingBudgetMs: number | null }
    ```
    The rules are in Approach & Key Decisions. `server_failed` isn't decided here; `cascadeScan` sets it.
- **Success criteria:**
  - `npm test` runs.
  - Rule tests cover confident, escalate on fit, over budget, no estimate, no budget (with and without an estimate), score exactly equal to the threshold (answers), predicted exactly equal to the remainder (escalates), and a negative remainder.
  - The config test asserts the exported threshold equals the JSON value.
  - `npx tsc --noEmit` passes.

### Task 9 — Letterbox, postprocess and sample accuracy

- **Objective:** Pure phone pre- and postprocessing that matches spec 05.
- **Files:**
  - `app/services/letterbox.ts`
  - `app/services/postprocess.ts`
  - `app/services/sampleAccuracy.ts`
  - `app/tests/services/letterbox.test.ts`
  - `app/tests/services/postprocess.test.ts`
  - `app/tests/services/sampleAccuracy.test.ts`
- **Details:**
  - Every constant comes from `detectionConfig`.
  - **`letterbox.ts`:**
    - `letterboxPads(width, height)` reproduces LetterBox's rounding with gain 1.
    - `buildInputTensor(rgba, width, height)` throws unless `max(w, h) === inputSize`. It returns a `Float32Array` of `3·S·S` values in NCHW order, from 0 to 1, with `padValue/255` in the padding.
  - **`postprocess.ts`:** a port of `ultralytics.utils.nms.non_max_suppression` for the default arguments `pipeline.postprocess` uses (read the installed source).
    1. Raw layout `[84][8400]`. Keep anchors whose max class score is > `confThreshold`, with the class as the argmax.
    2. Convert xywh to xyxy.
    3. Sort by confidence, descending, and cap at `max_nms`.
    4. Run class-aware NMS by offsetting boxes by `class * max_wh`, with IoU > `iouThreshold` suppressing, keeping at most `maxDetections`.
    5. Subtract the pads and clip to the image, as `ops.scale_boxes` does.
    - `imageScore` returns the mean confidence, or 0 when there are no detections.
  - **`sampleAccuracy.ts`:** `countFound(detections, groundTruth) -> { found, known }`, ported from `score_accuracy`.
  - The tests load `tests/fixtures/detection-reference.json` and rebuild each dense raw tensor from `columns`.
- **Success criteria:**
  - For every fixture: the detection count and classes are equal, boxes match within 1e-3 px, confidences within 1e-6, `imageScore` within 1e-6, the pads are equal, and `found` and `known` are equal.
  - A synthetic 2×1 RGBA tensor test checks the NCHW order and the pad fill.
  - `npm test` and `tsc` pass.

### Task 10 — Session summary and the scan record

- **Objective:** Pure aggregation and record building.
- **Files:**
  - `app/services/sessionSummary.ts`
  - `app/services/detectionScanRecord.ts`
  - `app/services/detectionScanClient.ts`
  - `app/tests/services/sessionSummary.test.ts`
  - `app/tests/services/detectionScanRecord.test.ts`
- **Details:**
  - Define a `ScanOutcome` type in `detectionScanRecord.ts`. It holds everything one scan produced:
    - the photo source, `sample_image_id`, the image size and the payload
    - the decision inputs and the `cascadeRule` result
    - the escalation failure, if any
    - the phone run: timings, detections, score and found
    - the optional server run: round trip, compute, request id, detections, score, found, and its role (escalation or other_path)
    - `known`, `totalWaitMs` and `budgetMet`
  - `buildDetectionScanRecord(outcome)` returns the snake_case body for task 6's contract.
  - `summarize(outcomes)` returns:
    - scan count and the phone share (`path` phone)
    - server calls avoided (scans with no escalation)
    - server compute saved: phone answers × the median of the session's measured server compute times, or `null` when there are none ("not yet measured")
    - the split into phone, server and kept (the orange cases)
    - round trips skipped: the sum of the estimates on non-escalated scans that had one
    - GFLOPs avoided, and photos not uploaded
    - phone time discarded on escalated scans
    - objects missed against the server: samples where both ran, Σ max(0, server_found − shown_found), over the known objects
  - `postDetectionScan(record)` mirrors `postScanRecord`, but posts to `/detection-scans` and never throws.
- **Success criteria:**
  - The builder emits every contract field for each path and reason.
  - The summary is tested on a mixed list: the counts and splits agree with the inputs, the median is correct for odd and even counts, and the "not yet measured" case is covered.
  - `npm test` and `tsc` pass.

### Task 11 — Native phone path and sources

- **Objective:** Decode, detect and prepare photos on the device, and load the samples. The UI is still the old one.
- **Files:**
  - `app/package.json` and `app/package-lock.json`
  - `app/app.json`
  - `app/services/preparePhoto.ts`
  - `app/services/decodeImage.ts`
  - `app/services/localDetector.ts`
  - `app/services/offloadClient.ts`
  - `app/services/cocoSamples.ts`
  - `app/services/budgetSetting.ts`
  - `app/services/pickPhoto.ts`
- **Details:**
  - Install the packages with `npx expo install expo-camera @shopify/react-native-skia`, then add the plugin and permission strings.
  - **`preparePhoto`:**
    - A sample whose file is already 640 on its long side returns the bundled bytes untouched.
    - Anything else is resized through `ImageManipulator` so the long side is 640, then saved as JPEG q0.85. That writes upright pixels.
    - It returns `{ bytes, width, height, byteCount, prepareMs }` and throws if the result isn't 640 on its long side.
  - **`decodeImage`:** `Skia.Data.fromBytes` → `Skia.Image.MakeImageFromEncoded` → `readPixels` (RGBA_8888, unpremultiplied). Throw on null.
  - **`localDetector`:**
    - Load `yolov8n.tflite` once with `['core-ml']`, then run one discarded warmup at the input size.
    - `detectOnPhone(bytes)` returns detections, score, `decodeMs` (decode + `buildInputTensor`), `modelMs` and `postprocessMs`.
    - Keep `localInference`'s load-once/retry pattern and its preload status.
  - **`offloadClient`:** add `detectImage(bytes)`, which posts raw `image/jpeg` to `/detect`. Validate the `DetectResponse` shape and return the round trip, `compute_ms`, `request_id` and the detections. Keep `request` and `checkHealth`. `classifyImage` is removed in task 13, together with its last caller.
  - **`cocoSamples`:** one literal `require` per new sample file, keyed by filename, with ground truth from `samples.json`. Add a test-free assertion that every entry has a module.
  - **`budgetSetting`:** read and write `budget.json` in `Paths.document`. The default is 200; `null` means none, and only the `BUDGET_PRESETS` values are valid.
  - **`pickPhoto`:** add `sample: CocoSample | null` to `ChosenPhoto`, replacing `trueSpecies`. Keep `pickFromLibrary`, and drop `pickFromCamera` in task 13.
- **Success criteria:**
  - `tsc` and `npm test` pass.
  - No file under `app/services/` imports `jpeg-js` except the soon-deleted `localInference.ts`.

### Task 12 — Scan orchestration and its integration test

- **Objective:** Wire the phone run, the rule, the escalation and the other path into one testable function, plus the hooks.
- **Files:**
  - `app/services/cascadeScan.ts`
  - `app/hooks/useDetectionScan.ts`
  - `app/hooks/useSession.ts`
  - `app/hooks/useBudget.ts`
  - `app/tests/services/cascadeScan.test.ts`
- **Details:**
  - **`runCascadeScan(photo, prepared, options, deps)`.** `deps` is `{ detectOnPhone, detectOnServer, getEstimate, recordOffload, now, onAnswer }`.
    1. Read the estimate once, before the phone runs.
    2. Run the phone.
    3. Call `decideCascade` with `phoneMs` = decode + model + postprocess.
    4. On escalate, call the server. On failure, set `path: phone_kept`, `reason: server_failed` and the failure fields. On success, call `recordOffload(roundTrip)`.
    5. Call `onAnswer` with the shown result before anything else.
    6. If the other-path option is on and the server didn't run, run it and attach it as `other_path`.
    7. Score `found`/`known` for samples.
    8. Return the `ScanOutcome`.
  - `total_wait_ms` runs from phone start to the answer.
  - Every async boundary is wrapped, and a failure surfaces in the outcome rather than throwing (coding guidelines).
  - **`useDetectionScan`:** runs it with real dependencies. It shows the answer at `onAnswer`, then `postDetectionScan(buildDetectionScanRecord(outcome))` after a paint yield. A failed post sets a device-side "record not sent" note and never blocks the next scan. A newer scan supersedes a stale one, as `useScan` does.
  - **`useSession`:** keeps the outcomes and `reset`.
  - **`useBudget`:** wraps `budgetSetting`.
- **Success criteria:**
  - Jest tests with fake dependencies cover:
    - a confident scan: the server is never called and the path is phone
    - an escalation that succeeds: the path is server and `recordOffload` is called
    - over budget, no estimate and no budget
    - an escalation that fails: the path is phone_kept, the reason is server_failed, and the failure fields are filled
    - the other path on after a phone answer: the server run is attached as other_path
    - the other path on after an escalation: there's no second server call
    - `onAnswer` fires before the other-path call starts
  - `npm test` and `tsc` pass.

### Task 13 — The detection app UI, and removing the bird app

- **Objective:** Build the screens from `ui-mocks/final-demo-detection-app.html` and delete every bird screen and asset.
- **Files:**
  - `app/App.tsx`, `app/screens/DetectScreen.tsx` and every new `app/components/*.tsx` in the table
  - `app/services/explain.ts`
  - `app/theme/tokens.ts` and `app/theme/useTheme.ts`
  - `app/app.json`, `app/package.json` and `app/README.md`
  - the deletions listed in the table
- **Details:**
  - Before touching any UI, read the `apple-ui-mocks` skill and the mockup (project memory: full iOS system mode).
  - **Viewfinder (card 1):**
    - an always-dark `CameraView` (`expo-camera`), a shutter (`takePictureAsync`), a library tile opening `PhotoSourceSheet` (samples first), the session capsule opening `SessionSummarySheet`, and ⚙︎ opening `SettingsSheet`
    - permission is requested on first use; if it's denied, `CameraPermissionNotice` offers `Linking.openSettings()`, and samples and the library still scan
  - **Result (cards 2 and 5):** the frozen prepared image with `DetectionBoxes` scaled to the displayed size, labels above the boxes, a `RouteChip`, and a `ResultPanel` with counts by class, "Nothing found" when empty, "How did it get this?" and Done.
  - **`ExplainerSheet`:** cards 3, 4, 9 and 10. The sentences and rows come from `explain.ts`. Each figure carries a `SourceTag`. The test-set row comes from `detectionConfig`.
  - Two copy rules on top of the mockup:
    - The fit sentence says the estimate fit the budget left after the phone ran.
    - A camera or library photo shows "No known answer".
  - **`SettingsSheet`:** the budget segmented control, the estimate and its age, the server address with its health probe, the probe settings (moved over from `ScanScreen`), and the other-path switch.
  - Sheets are `Modal` with `presentationStyle="pageSheet"`, and they follow `useColorScheme` through `useTheme`.
  - Delete the bird files and assets, remove `jpeg-js` and `classifyImage`, and set `userInterfaceStyle` to automatic.
  - Rewrite `app/README.md`: what the app is, `npm test`, and the new dev and preview build requirement.
- **Success criteria:**
  - `tsc` and `npm test` pass.
  - `grep -rE "jpeg-js|cub200|birds|classifyImage|species" app --include=*.ts --include=*.tsx --include=*.json --exclude-dir=node_modules` finds nothing.
  - `npx expo export --platform ios` bundles without errors.
  - The on-device acceptance checks (live viewfinder, dark mode, `preview` build scans on each path) are listed for the user in the README, because they need a build.

### Task 14 — Regression test run

- **Objective:** Run every test that exercises code added or modified in this plan, and confirm all pass.
- **Files:** none changed
- **Success criteria:**
  - `cd app && npm test && npx tsc --noEmit` passes.
  - `cd database && ruff check . && mypy . && pytest` passes.
  - `cd server && ruff check . && mypy . && pytest` passes.
  - `cd training && ruff check . && pytest` passes, and mypy shows only the 9 pre-existing errors.
