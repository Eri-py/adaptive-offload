# Implementation Report — Latency Calibration

**Feature:** Latency Calibration — `features/final-demo/08-latency-calibration/`

## Tasks

| # | Task | Outcome |
|---|------|---------|
| 1 | Migration 0009 and model columns | completed |
| 2 | Scan-record contract accepts calibration and estimate inputs | completed |
| 3 | Calibration manifest command | completed |
| 4 | Server calibration image endpoints | completed |
| 5 | Round-trip model and reworked network estimate (app) | completed |
| 6 | Record estimate inputs; calibration source; Settings Network rows | completed |
| 7 | Calibration client and pure run loop | completed |
| 8 | Calibration UI and wiring | completed |
| 9 | Fit command | completed |
| 10 | Live evaluation excludes calibration scans | completed |
| 11 | Regression test run | completed |

## Files changed

**Added**
- `app/assets/models/round-trip-model.json`
- `app/components/CalibrationScreen.tsx`
- `app/hooks/useCalibrationRun.ts`
- `app/services/calibrationClient.ts`
- `app/services/calibrationRun.ts`
- `app/services/roundTripModel.ts`
- `app/tests/services/calibrationRun.test.ts`
- `app/tests/services/networkEstimate.test.ts`
- `app/tests/services/roundTripModel.test.ts`
- `database/migrations/versions/0009_add_estimate_inputs_to_detection_scans.py`
- `database/tests/common/test_estimate_inputs_migration.py`
- `features/final-demo/08-latency-calibration/implementation.md`
- `features/final-demo/08-latency-calibration/spec.md`
- `server/api/contracts/calibration.py`
- `server/api/controller/calibration.py`
- `server/api/services/calibration/__init__.py`
- `server/api/services/calibration/manifest.py`
- `server/tests/controller/test_calibration.py`
- `server/tests/services/calibration/__init__.py`
- `server/tests/services/calibration/test_manifest.py`
- `training/analysis/latency/__init__.py`
- `training/analysis/latency/fit.py`
- `training/analysis/latency/records.py`
- `training/analysis/latency/report.py`
- `training/coco/cascade/calibration_manifest.py`
- `training/tests/analysis/latency/__init__.py`
- `training/tests/analysis/latency/test_fit.py`
- `training/tests/analysis/latency/test_records.py`
- `training/tests/analysis/latency/test_report.py`
- `training/tests/coco/cascade/test_calibration_manifest.py`
- `ui-mocks/final-demo-calibration.html`

**Edited**
- `app/components/SettingsSheet.tsx`
- `app/hooks/useDetectionScan.ts`
- `app/hooks/useNetworkMonitor.ts`
- `app/package.json`
- `app/package-lock.json`
- `app/screens/DetectScreen.tsx`
- `app/services/cascadeScan.ts`
- `app/services/detectionScanRecord.ts`
- `app/services/networkEstimate.ts`
- `app/services/offloadClient.ts`
- `app/services/pickPhoto.ts`
- `app/tests/services/cascadeScan.test.ts`
- `app/tests/services/detectionScanRecord.test.ts`
- `app/tests/services/explain.test.ts`
- `app/tests/services/sessionSummary.test.ts`
- `database/common/models.py`
- `database/tests/common/test_detection_scan_migration.py`
- `server/api/contracts/detection_scans.py`
- `server/api/core/app.py`
- `server/api/core/config.py`
- `server/api/dependencies/providers.py`
- `server/tests/controller/test_detection_scans.py`
- `server/tests/test_integration_detection_scans.py`
- `training/analysis/live/evaluate.py`
- `training/analysis/live/metrics.py`
- `training/analysis/live/report.py`
- `training/tests/analysis/live/test_evaluate.py`
- `training/tests/analysis/live/test_metrics.py`
- `training/tests/analysis/live/test_report.py`

**Deleted:** none.

## Tests

**Unit**
- **Database**
  - `database/tests/common/test_estimate_inputs_migration.py` (3): migration 0009 adds and drops the four columns, and follows 0008 in the revision chain.
  - `database/tests/common/test_detection_scan_migration.py` (1, edited): 0008 matches the model, excluding the columns 0009 adds.
- **Server**
  - `server/tests/controller/test_detection_scans.py` (7, 2 new): a calibration record with estimate inputs is accepted, and an unknown estimator is rejected.
  - `server/tests/controller/test_calibration.py` (5): entry JSON and bytes, the same index gives the same image, 404 past the end, 503 for a missing JPEG, and 503 for a missing manifest while other routes still work.
  - `server/tests/services/calibration/test_manifest.py` (4): manifest loading, caching, and failures not being cached.
- **Training**
  - `training/tests/coco/cascade/test_calibration_manifest.py` (3): test-split ids only, in split order; ineligible images are dropped; the output is deterministic.
  - `training/tests/analysis/latency/test_fit.py` (6): known coefficients are recovered; the 80/20 split boundary; refusal under 30 scans writes nothing; reruns give identical outputs; the asset matches the app's schema.
  - `training/tests/analysis/latency/test_report.py` (2): the findings text and the figure.
  - `training/tests/analysis/live/test_metrics.py` (18, new tests added): the calibration split and the calibration accuracy shares and confidence intervals.
  - `training/tests/analysis/live/test_report.py` (8, new tests added): the Calibration accuracy section, with numbers and with no data.
- **App**
  - `app/tests/services/roundTripModel.test.ts` (6): parsing and validation, the prediction arithmetic, and the clamp.
  - `app/tests/services/networkEstimate.test.ts` (8): probes do not evict fresh offloads, stale offloads are ignored, the model is chosen over the fallback, and the estimator fields are set.
  - `app/tests/services/calibrationRun.test.ts` (5): fetch → wait → scan order, wait bounds, consecutive-failure stop, stop mid-wait, and the counts.
  - `app/tests/services/cascadeScan.test.ts` (17, edited): the estimate is requested for the payload size, and the estimate inputs are copied to the outcome.
  - `app/tests/services/detectionScanRecord.test.ts` (7, edited): the four new fields and the calibration source.
  - `app/tests/services/explain.test.ts` (14, edited) and `app/tests/services/sessionSummary.test.ts` (7, edited): fixtures updated for the new outcome fields.

**Integration**
- `server/tests/test_integration_detection_scans.py` (4, 1 new): a calibration record with all its fields round-trips into Postgres.
- `training/tests/analysis/latency/test_records.py` (1): reads calibration rows from Postgres, filtered and ordered.
- `training/tests/analysis/live/test_evaluate.py` (6, 1 new): calibration rows leave the existing report unchanged and appear only in the new section.

All tests pass:

| Suite | Result |
|---|---|
| database | 7 |
| server | 52 |
| training | 353 |
| app Jest | 167 |
| `tsc` | clean |
| `ruff` | clean |
| `expo export` (android) | succeeds |

## Commits

`fix/app-startup-error-screen..HEAD` on `feature/final-demo-08-latency-calibration`, from `00fa51a` (Add feature spec) through Task 10.

## Notable events

- **Task 1:** also edited `database/tests/common/test_detection_scan_migration.py`, which compares 0008 against the whole model and failed once 0009's columns were added.
- **Tasks 5, 6 and 8:** touched files outside their lists to keep the app compiling and wired:
  - Task 5: `SettingsSheet.tsx`
  - Task 6: `useNetworkMonitor.ts`, `DetectScreen.tsx`, and the fixtures in `explain.test.ts` and `sessionSummary.test.ts`
  - Task 8: `useDetectionScan.ts`
