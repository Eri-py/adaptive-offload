# Detection app — Implementation Report

- **Feature:** Detection app (spec 06 of the final demo)
- **Feature directory:** `features/final-demo/06-detection-app/`
- **Branch:** `feature/final-demo-06-detection-app`, cut from `main`

## Tasks

| # | Task | Outcome |
|---|------|---------|
| 1 | Test-set figure in `detection.json` | completed |
| 2 | Samples: 640 long side, upright | completed |
| 3 | Parity fixture generator | completed |
| 4 | Run the data steps (needs Postgres) | completed |
| 5 | `detection_scans` model and migration 0008 | completed |
| 6 | `POST /detection-scans` | completed |
| 7 | Server integration test | completed |
| 8 | App test runner, config and cascade rule | completed |
| 9 | Letterbox, postprocess and sample accuracy | completed |
| 10 | Session summary and the scan record | completed |
| 11 | Native phone path and sources | completed |
| 12 | Scan orchestration and its integration test | completed |
| 13 | The detection app UI, and removing the bird app | completed |
| 14 | Regression test run | completed |

A further commit after task 13, `52c0cb4`, removed the remaining bird code from the server and training at the user's direction (see Notable events).

## Files changed

From `git diff --name-status -M main...HEAD`, with the workflow artifacts left out.

### Added (85)

- `app/assets/coco-samples/000000053624.jpg`
- `app/assets/coco-samples/000000110972.jpg`
- `app/assets/coco-samples/000000138979.jpg`
- `app/assets/coco-samples/000000229747.jpg`
- `app/assets/coco-samples/000000230008.jpg`
- `app/assets/coco-samples/000000231097.jpg`
- `app/assets/coco-samples/000000256868.jpg`
- `app/assets/coco-samples/000000260925.jpg`
- `app/assets/coco-samples/000000291619.jpg`
- `app/assets/coco-samples/000000312278.jpg`
- `app/assets/coco-samples/000000320743.jpg`
- `app/assets/coco-samples/000000356261.jpg`
- `app/assets/coco-samples/000000371042.jpg`
- `app/assets/coco-samples/000000397639.jpg`
- `app/assets/coco-samples/000000443498.jpg`
- `app/assets/coco-samples/000000447169.jpg`
- `app/assets/coco-samples/000000467848.jpg`
- `app/assets/coco-samples/000000499031.jpg`
- `app/assets/coco-samples/000000514979.jpg`
- `app/assets/coco-samples/000000532575.jpg`
- `app/assets/coco-samples/000000578093.jpg`
- `app/components/CameraPermissionNotice.tsx`
- `app/components/DetectionBoxes.tsx`
- `app/components/ExplainerSheet.tsx`
- `app/components/FrozenFrame.tsx`
- `app/components/LibraryTile.tsx`
- `app/components/PhotoSourceSheet.tsx`
- `app/components/ResultPanel.tsx`
- `app/components/RouteChip.tsx`
- `app/components/SessionCapsule.tsx`
- `app/components/SessionSummarySheet.tsx`
- `app/components/SettingsSheet.tsx`
- `app/components/SheetFrame.tsx`
- `app/components/ShutterButton.tsx`
- `app/components/SourceTag.tsx`
- `app/components/StageGlyph.tsx`
- `app/hooks/useBudget.ts`
- `app/hooks/useDetectionScan.ts`
- `app/hooks/usePhotoCapture.ts`
- `app/hooks/useSampleUris.ts`
- `app/hooks/useServerSettings.ts`
- `app/hooks/useSession.ts`
- `app/screens/DetectScreen.tsx`
- `app/services/budgetSetting.ts`
- `app/services/cascadeRule.ts`
- `app/services/cascadeScan.ts`
- `app/services/cocoSamples.ts`
- `app/services/decodeImage.ts`
- `app/services/detectionConfig.ts`
- `app/services/detectionScanClient.ts`
- `app/services/detectionScanRecord.ts`
- `app/services/explain.ts`
- `app/services/letterbox.ts`
- `app/services/localDetector.ts`
- `app/services/postprocess.ts`
- `app/services/preparePhoto.ts`
- `app/services/resultSummary.ts`
- `app/services/sampleAccuracy.ts`
- `app/services/sessionSummary.ts`
- `app/tests/fixtures/detection-reference.json`
- `app/tests/services/cascadeRule.test.ts`
- `app/tests/services/cascadeScan.test.ts`
- `app/tests/services/detectionConfig.test.ts`
- `app/tests/services/detectionScanRecord.test.ts`
- `app/tests/services/explain.test.ts`
- `app/tests/services/letterbox.test.ts`
- `app/tests/services/postprocess.test.ts`
- `app/tests/services/resultSummary.test.ts`
- `app/tests/services/sampleAccuracy.test.ts`
- `app/tests/services/sessionSummary.test.ts`
- `app/theme/useTheme.ts`
- `database/migrations/versions/0008_create_detection_scans_table.py`
- `database/tests/common/test_detection_scan_migration.py`
- `features/final-demo/06-detection-app/implementation.md`
- `features/final-demo/06-detection-app/spec.md`
- `server/api/contracts/detection_scans.py`
- `server/api/contracts/health.py`
- `server/api/controller/detection_scans.py`
- `server/api/services/detection_scans/record.py`
- `server/tests/controller/test_detection_scans.py`
- `server/tests/services/detection_scans/test_record.py`
- `server/tests/test_integration_detection_scans.py`
- `training/coco/cascade/fixtures.py`
- `training/tests/coco/cascade/test_fixtures.py`
- `ui-mocks/final-demo-detection-app.html`

### Edited (43)

- `.claude/agents/implementer.md`
- `.claude/coding-guidelines.md`
- `HANDOFF.md`
- `app/App.tsx`
- `app/README.md`
- `app/app.json`
- `app/assets/coco-samples/samples.json`
- `app/assets/models/detection.json`
- `app/components/GroupedSection.tsx`
- `app/components/ListRow.tsx`
- `app/components/SegmentedControl.tsx`
- `app/package-lock.json`
- `app/package.json`
- `app/services/offloadClient.ts`
- `app/services/pickPhoto.ts`
- `app/theme/tokens.ts`
- `app/tsconfig.json`
- `database/common/models.py`
- `database/tests/common/test_models.py`
- `findings/birds.md`
- `findings/detection-cascade.md`
- `server/api/controller/detection.py`
- `server/api/controller/health.py`
- `server/api/core/app.py`
- `server/api/core/config.py`
- `server/api/dependencies/providers.py`
- `server/api/services/detection/detect.py`
- `server/api/services/detection/model.py`
- `server/pyproject.toml`
- `server/tests/conftest.py`
- `server/tests/core/test_app.py`
- `server/tests/core/test_wiring.py`
- `server/tests/services/detection/test_detect.py`
- `server/tests/test_integration_detect.py`
- `training/coco/cascade/detection_config.py`
- `training/coco/cascade/evaluate.py`
- `training/coco/cascade/samples.py`
- `training/pyproject.toml`
- `training/shared/__init__.py`
- `training/shared/routing.py`
- `training/tests/coco/cascade/test_detection_config.py`
- `training/tests/coco/cascade/test_evaluate.py`
- `training/tests/coco/cascade/test_samples.py`

### Renamed (3)

- `training/birds/router/latency_budget_boundary.png` → `findings/birds-latency-budget-boundary.png`
- `server/api/services/classification/__init__.py` → `server/api/services/detection_scans/__init__.py`
- `server/api/services/scans/__init__.py` → `server/tests/services/detection_scans/__init__.py`

### Deleted (112)

- `app/assets/birds/10116.jpg`
- `app/assets/birds/1076.jpg`
- `app/assets/birds/1116.jpg`
- `app/assets/birds/11501.jpg`
- `app/assets/birds/1176.jpg`
- `app/assets/birds/2444.jpg`
- `app/assets/birds/5141.jpg`
- `app/assets/birds/5214.jpg`
- `app/assets/birds/6254.jpg`
- `app/assets/birds/7739.jpg`
- `app/assets/birds/8243.jpg`
- `app/assets/birds/8481.jpg`
- `app/assets/birds/8693.jpg`
- `app/assets/birds/8996.jpg`
- `app/assets/birds/9132.jpg`
- `app/assets/birds/expected.json`
- `app/assets/coco-samples/000000054967.jpg`
- `app/assets/coco-samples/000000109827.jpg`
- `app/assets/coco-samples/000000140929.jpg`
- `app/assets/coco-samples/000000225946.jpg`
- `app/assets/coco-samples/000000227491.jpg`
- `app/assets/coco-samples/000000234526.jpg`
- `app/assets/coco-samples/000000259571.jpg`
- `app/assets/coco-samples/000000263068.jpg`
- `app/assets/coco-samples/000000280325.jpg`
- `app/assets/coco-samples/000000313130.jpg`
- `app/assets/coco-samples/000000320490.jpg`
- `app/assets/coco-samples/000000346905.jpg`
- `app/assets/coco-samples/000000367818.jpg`
- `app/assets/coco-samples/000000374083.jpg`
- `app/assets/coco-samples/000000416837.jpg`
- `app/assets/coco-samples/000000448263.jpg`
- `app/assets/coco-samples/000000468632.jpg`
- `app/assets/coco-samples/000000491613.jpg`
- `app/assets/coco-samples/000000515579.jpg`
- `app/assets/coco-samples/000000534601.jpg`
- `app/assets/coco-samples/000000566758.jpg`
- `app/assets/models/cub200-species.json`
- `app/assets/models/small.tflite`
- `app/components/DecisionCard.tsx`
- `app/components/NetworkEstimateCard.tsx`
- `app/components/ResultSection.tsx`
- `app/components/SourcePicker.tsx`
- `app/components/VerdictCard.tsx`
- `app/hooks/useScan.ts`
- `app/screens/ScanScreen.tsx`
- `app/services/localInference.ts`
- `app/services/prepareImage.ts`
- `app/services/routingRule.ts`
- `app/services/samples.ts`
- `app/services/scanRecordClient.ts`
- `app/types/jpeg-js.d.ts`
- `server/api/contracts/classification.py`
- `server/api/contracts/scans.py`
- `server/api/controller/classification.py`
- `server/api/controller/scans.py`
- `server/api/services/classification/classify.py`
- `server/api/services/classification/model.py`
- `server/api/services/classification/preprocess.py`
- `server/api/services/classification/request_log.py`
- `server/api/services/scans/record.py`
- `server/tests/controller/test_classification.py`
- `server/tests/controller/test_scans.py`
- `server/tests/services/classification/__init__.py`
- `server/tests/services/classification/test_classify.py`
- `server/tests/services/classification/test_preprocess.py`
- `server/tests/services/classification/test_request_log.py`
- `server/tests/services/scans/__init__.py`
- `server/tests/services/scans/test_record.py`
- `server/tests/test_integration_classify.py`
- `server/tests/test_integration_scans.py`
- `training/birds/__init__.py`
- `training/birds/config.py`
- `training/birds/dataset/__init__.py`
- `training/birds/dataset/download.py`
- `training/birds/dataset/splits.py`
- `training/birds/evaluation/__init__.py`
- `training/birds/evaluation/evaluate.py`
- `training/birds/evaluation/metrics.py`
- `training/birds/evaluation/predictions.py`
- `training/birds/evaluation/records.py`
- `training/birds/evaluation/store.py`
- `training/birds/evaluation/summary.py`
- `training/birds/export.py`
- `training/birds/modeling/__init__.py`
- `training/birds/modeling/build.py`
- `training/birds/router/__init__.py`
- `training/birds/router/boundary_plot.py`
- `training/birds/router/budget_experiment.py`
- `training/birds/router/conditions.py`
- `training/birds/router/policies.py`
- `training/birds/train.py`
- `training/tests/birds/__init__.py`
- `training/tests/birds/dataset/__init__.py`
- `training/tests/birds/dataset/test_splits.py`
- `training/tests/birds/evaluation/__init__.py`
- `training/tests/birds/evaluation/test_evaluate.py`
- `training/tests/birds/evaluation/test_metrics.py`
- `training/tests/birds/evaluation/test_predictions.py`
- `training/tests/birds/evaluation/test_records.py`
- `training/tests/birds/evaluation/test_store.py`
- `training/tests/birds/evaluation/test_summary.py`
- `training/tests/birds/modeling/__init__.py`
- `training/tests/birds/modeling/test_build.py`
- `training/tests/birds/router/__init__.py`
- `training/tests/birds/router/test_boundary_plot.py`
- `training/tests/birds/router/test_budget_experiment.py`
- `training/tests/birds/router/test_conditions.py`
- `training/tests/birds/router/test_policies.py`
- `training/tests/birds/test_config.py`
- `training/tests/birds/test_export.py`
- `training/tests/birds/test_train.py`

## Tests

### Unit

| File | Tests | Covers |
|------|------:|--------|
| `app/tests/services/detectionConfig.test.ts` | 5 | Reading `detection.json`, including the `cascade.test` figures |
| `app/tests/services/cascadeRule.test.ts` | 10 | `decideCascade`: confident, escalate, budget skip, no budget, no estimate |
| `app/tests/services/letterbox.test.ts` | 27 | Letterbox gain and pads, including the `-0` rounding case |
| `app/tests/services/postprocess.test.ts` | 26 | NMS port against all 24 Python reference fixtures |
| `app/tests/services/sampleAccuracy.test.ts` | 26 | Matched-object accuracy against the 24 fixtures |
| `app/tests/services/sessionSummary.test.ts` | 7 | Session counts, medians and shares |
| `app/tests/services/detectionScanRecord.test.ts` | 6 | Building the `/detection-scans` record and `phoneMsOf` |
| `app/tests/services/explain.test.ts` | 13 | Explainer kicker, sentence, stage rows and source labels per path and reason |
| `app/tests/services/resultSummary.test.ts` | 2 | Per-class counts and the "Nothing found" title |
| `server/tests/controller/test_detection_scans.py` | 10 | `POST /detection-scans` validation, success and recorder failure |
| `server/tests/services/detection_scans/test_record.py` | 2 | Mapping a request onto a `DetectionScan` row |
| `server/tests/services/detection/test_detect.py` | 4 | Detection run; `ImageDecodeError` now comes from `detect.py` |
| `server/tests/core/test_app.py` | 4 | Startup warm-up, routes present (`/classify` and `/scans` absent), CUDA refusal |
| `server/tests/core/test_wiring.py` | 2 | Dotenv paths and the detect-logger provider |
| `database/tests/common/test_models.py` | 1 | ORM metadata includes `detection_scans` |
| `training/tests/coco/cascade/test_detection_config.py` | 10 | `CascadeTest` and `write_cascade_test` |
| `training/tests/coco/cascade/test_evaluate.py` | 7 | `cascade_test` figure from the evaluation report |
| `training/tests/coco/cascade/test_samples.py` | 10 | Eligibility (640 long side, upright) and selection |
| `training/tests/coco/cascade/test_fixtures.py` | 6 | Pads, sparsify/densify round trip, entry and fixture building |

### Integration

| File | Tests | Covers |
|------|------:|--------|
| `app/tests/services/cascadeScan.test.ts` | 17 | `runCascadeScan` end to end with stubbed phone, server and recorder |
| `server/tests/test_integration_detection_scans.py` | 3 | `POST /detection-scans` writing to an ephemeral Postgres |
| `server/tests/test_integration_detect.py` | 1 | `/detect` logging one row to an ephemeral Postgres (docstring edit only) |
| `database/tests/common/test_detection_scan_migration.py` | 1 | Migration 0008 upgrade and downgrade on an ephemeral Postgres |

All tests pass: app 139 (Jest) with `tsc` clean; database 4; server 39; training 256.

## Commits

`main..HEAD` on `feature/final-demo-06-detection-app`: `f79739d` (plan) through `52c0cb4`. The branch also carries the spec and handoff commits `42373a0` and `c80a660`, which are not on `main`.

## Notable events

- **Sample conflict before task 2.** The spec asked for 640-px photos but the sample set had seven that were not. The user chose to replace them, so task 2 filters by size and orientation and task 4 redrew the samples (21 of 24 changed).
- **Task 14 failed on its first run.** Task 13 deleted `app/assets/models/cub200-species.json`, which the server's `/classify` loaded at startup, so `test_startup_fails_clearly_without_cuda` failed. The user then said all bird code could be deleted. Commit `52c0cb4` removed `/classify`, `/scans`, `training/birds/` and their tests. Detection took over `require_cuda` and `ImageDecodeError`, and `/health` now reports the detection model. `findings/birds.md` stays, with its figure moved to `findings/`. The bird database tables, ORM models and migrations 0004–0006 were left in place. Task 14 then passed.
- **Out-of-list edits accepted:** `app/tsconfig.json` gained `"types": ["jest"]` (task 8). Task 13 added `react-native-safe-area-context` and helper components and hooks that were not in the plan's file table.
