# Progress

## Task 1 — Migration 0009 and model columns
- Status: completed
- Started: 2026-12-07 02:12:20
- Completed: 2026-12-07 02:13:18
- Notes: Also edited test_detection_scan_migration.py to exclude 0009 columns (it compares 0008 against the whole model).

## Task 2 — Scan-record contract accepts calibration and estimate inputs
- Status: completed
- Started: 2026-12-07 02:13:18
- Completed: 2026-12-07 02:14:12
- Notes: record.py unchanged: it builds rows from model_dump().

## Task 3 — Calibration manifest command
- Status: completed
- Started: 2026-12-07 02:14:12
- Completed: 2026-12-07 02:15:12
- Notes: Real run wrote 2014 test images to training/data/coco/calibration-manifest.json.

## Task 4 — Server calibration image endpoints
- Status: completed
- Started: 2026-12-07 02:15:12
- Completed: 2026-12-07 02:16:12
- Notes: —

## Task 5 — Round-trip model and reworked network estimate (app)
- Status: completed
- Started: 2026-12-07 02:16:12
- Completed: 2026-12-07 02:17:38
- Notes: SettingsSheet.tsx touched to keep compiling (getEstimate(null)).

## Task 6 — Record estimate inputs; calibration source; Settings Network rows
- Status: completed
- Started: 2026-12-07 02:17:38
- Completed: 2026-12-07 02:18:49
- Notes: Also touched useNetworkMonitor.ts (fitScans), DetectScreen.tsx (modelStatus prop), explain/sessionSummary tests fixtures; explain.ts/sessionSummary.ts needed no change.

## Task 7 — Calibration client and pure run loop
- Status: completed
- Started: 2026-12-07 02:18:49
- Completed: 2026-12-07 02:20:10
- Notes: —

## Task 8 — Calibration UI and wiring
- Status: completed
- Started: 2026-12-07 02:20:10
- Completed: 2026-12-07 02:22:04
- Notes: useDetectionScan.startScan now resolves with ScanResult. Last-scan header has no image id (state lacks it).

## Task 9 — Fit command
- Status: completed
- Started: 2026-12-07 02:22:04
- Completed: 2026-12-07 02:23:47
- Notes: —

## Task 10 — Live evaluation excludes calibration scans
- Status: completed
- Started: 2026-12-07 02:23:47
- Completed: 2026-12-07 02:25:18
- Notes: —

## Task 11 — Regression test run
- Status: completed
- Started: 2026-12-07 02:25:18
- Completed: 2026-12-07 02:25:55
- Notes: database 7, server 52, training 353, app Jest 167 passed; tsc clean; ruff clean; expo export ok.

