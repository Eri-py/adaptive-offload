# Progress — Detection Paths

## Task 1 — Detection tables
- Status: completed
- Started: 2026-12-06 19:28:21
- Completed: 2026-12-06 19:29:20
- Notes: Also extended database/tests/common/test_models.py round-trip and added test_detection_migration.py (migration-vs-model check).

## Task 2 — Shared settings, pipeline and split
- Status: completed
- Started: 2026-12-06 19:29:20
- Completed: 2026-12-06 19:30:40
- Notes: non_max_suppression lives in ultralytics.utils.nms in 8.4.82.

## Task 3 — `detection.json` reader/writer
- Status: completed
- Started: 2026-12-06 19:30:40
- Completed: 2026-12-06 19:31:28
- Notes: Added DETECTION_CONFIG_PATH to config.py.

## Task 4 — Export YOLOv8n with a parity gate
- Status: completed
- Started: 2026-12-06 19:31:28
- Completed: 2026-12-06 19:33:33
- Notes: Parity: 50 images, 400 detections >= 0.3, 0 unmatched at IoU >= 0.9, worst image_score drift 0.00000. GFLOPs v8n 8.855, v8x 258.537. tflite 12,754,928 B; re-export byte-identical.

## Task 5 — Per-image records
- Status: completed
- Started: 2026-12-06 19:33:33
- Completed: 2026-12-06 19:35:17
- Notes: predictions.py imports private export._load_for_export.

## Task 6 — Tune the threshold on validation
- Status: completed
- Started: 2026-12-06 19:35:17
- Completed: 2026-12-06 19:36:36
- Notes: Escalate-all candidate is nextafter(max) so JSON stays finite; main raises if AUC undefined.

## Task 7 — Score the frozen threshold on test
- Status: completed
- Started: 2026-12-06 19:36:36
- Completed: 2026-12-06 19:37:44
- Notes: evaluate applies the escalate-when-score<threshold rule itself; must stay in step with tune.

## Task 8 — Bundle the sample photos
- Status: completed
- Started: 2026-12-06 19:37:44
- Completed: 2026-12-06 19:38:53
- Notes: Added SAMPLES_DIR to config.py.

## Task 9 — Server detection service
- Status: completed
- Started: 2026-12-06 19:38:53
- Completed: 2026-12-06 19:40:51
- Notes: Orchestrator check: real YOLOv8x via server detect() vs training pipeline on 000000000724.jpg: identical 3 detections, boxes and score (0.6942). First uncached call 10.5 s (no warm-up yet; Task 10 adds it).

## Task 10 — `/detect` endpoint, logging and startup wiring
- Status: completed
- Started: 2026-12-06 19:40:51
- Completed: 2026-12-06 19:42:38
- Notes: Also edited server/tests/core/test_app.py (classify warm-up test now stubs detection loaders) and test_wiring.py. Warm-up runs forward + one NMS; only verified with stubs.

## Task 11 — Integration: `/detect` end to end
- Status: completed
- Started: 2026-12-06 19:42:38
- Completed: 2026-12-06 19:43:10
- Notes: —

## Task 12 — Produce the records, threshold, test report and samples (needs the user)
- Status: completed
- Started: 2026-12-06 19:43:25
- Completed: 2026-12-06 19:50:02
- Notes: Threshold 0.8646 (val AUC 0.6585). Test: cascade 0.7715 vs server 0.7804, 286/2476 calls avoided (11.6%), gives up 0.0089 [0.0063,0.0119]. predictions 329 s. evaluate deterministic.

## Task 13 — Regression test run
- Status: completed
- Started: 2026-12-06 19:50:02
- Completed: 2026-12-06 19:50:40
- Notes: database 3, server 64, training 352 passed; 0 skipped; ruff clean; mypy only the 9 pre-existing training errors.

