# Implementation Report — Detection Paths

- **Feature:** Detection Paths: YOLO on Both Ends, With a Threshold Frozen on Validation
- **Feature directory:** `features/final-demo/05-detection-paths/`
- **Branch:** `feature/final-demo-05-detection-paths`, cut from `main` (`1c9d396`)

## Tasks

| # | Task | Outcome |
|---|------|---------|
| 1 | Detection tables | completed |
| 2 | Shared settings, pipeline and split | completed |
| 3 | `detection.json` reader/writer | completed |
| 4 | Export YOLOv8n with a parity gate | completed |
| 5 | Per-image records | completed |
| 6 | Tune the threshold on validation | completed |
| 7 | Score the frozen threshold on test | completed |
| 8 | Bundle the sample photos | completed |
| 9 | Server detection service | completed |
| 10 | `/detect` endpoint, logging and startup wiring | completed |
| 11 | Integration: `/detect` end to end | completed |
| 12 | Produce the records, threshold, test report and samples | completed |
| 13 | Regression test run | completed |

## Files changed

Derived from `git diff --name-status main...feature/final-demo-05-detection-paths`, excluding workflow artifacts.

**Added**
- `app/assets/coco-samples/` — 24 COCO test-half JPEGs and `samples.json`
- `app/assets/models/detection.json`, `app/assets/models/yolov8n.tflite`
- `database/migrations/versions/0007_create_detection_tables.py`
- `database/tests/common/test_detection_migration.py`
- `features/final-demo/05-detection-paths/spec.md`, `implementation.md`
- `findings/detection-cascade.md`
- `server/api/contracts/detection.py`, `server/api/controller/detection.py`
- `server/api/services/detection/{__init__,detect,model,request_log}.py`
- `server/tests/controller/test_detection.py`, `server/tests/test_integration_detect.py`
- `server/tests/services/detection/{__init__,test_detect,test_model,test_request_log}.py`
- `training/coco/cascade/{__init__,config,detection_config,evaluate,export,pipeline,predictions,samples,split,store,tune}.py`
- `training/tests/coco/cascade/{__init__,test_detection_config,test_evaluate,test_export,test_pipeline,test_predictions,test_samples,test_split,test_store,test_tune}.py`

**Modified**
- `database/common/models.py`, `database/tests/common/test_models.py`
- `server/api/core/app.py`, `server/api/core/config.py`, `server/api/dependencies/providers.py`, `server/pyproject.toml`
- `server/tests/conftest.py`, `server/tests/core/test_app.py`, `server/tests/core/test_wiring.py`

**Deleted** — none.

## Tests

**Unit**

| File | Tests | Covers |
|---|---|---|
| `database/tests/common/test_detection_migration.py` | 1 | Migration 0007 columns, order, types, nullability and keys match the models |
| `training/tests/coco/cascade/test_pipeline.py` | 8 | Letterbox shape and box round trip, NMS floor and suppression, image score |
| `training/tests/coco/cascade/test_split.py` | 5 | Split disjoint, excludes empty images, deterministic |
| `training/tests/coco/cascade/test_detection_config.py` | 6 | Settings and cascade writes don't clobber, byte-identical rewrites, read round trip |
| `training/tests/coco/cascade/test_export.py` | 8 | Parity comparison cases; failed gate leaves no artifact |
| `training/tests/coco/cascade/test_predictions.py` | 2 | Records carry a stub runner's detections, score, accuracy |
| `training/tests/coco/cascade/test_tune.py` | 8 | Known-answer threshold, tie-break, escalate-all, finite JSON threshold, validation-only loader |
| `training/tests/coco/cascade/test_evaluate.py` | 5 | Policy math, extremes, determinism, no threshold parameter |
| `training/tests/coco/cascade/test_samples.py` | 5 | Test-ids only, 12/12 split, determinism, short-side fill, vocabulary check, byte copy |
| `server/tests/services/detection/test_detect.py` | 4 | Boxes in original pixels, empty → score 0, decode errors |
| `server/tests/services/detection/test_model.py` | 3 | No-CUDA error, config parsing, missing config |
| `server/tests/controller/test_detection.py` | 5 | Response fields, 400, 503, logger failure, request id |
| `server/tests/core/test_app.py` | 5 (2 new) | Detection warm-up shape; routes include `/detect` |
| `server/tests/core/test_wiring.py` | 3 (1 new) | `get_detect_logger` wiring |

**Integration**

| File | Tests | Covers |
|---|---|---|
| `database/tests/common/test_models.py` | 1 (extended) | Round trip of every table on ephemeral Postgres, now including both new tables |
| `training/tests/coco/cascade/test_store.py` | 3 | Write/read and scoped rewrite on ephemeral Postgres |
| `server/tests/services/detection/test_request_log.py` | 3 | Logged row id matches; failures swallowed |
| `server/tests/test_integration_detect.py` | 1 | Real JPEG through `/detect` writes exactly one matching `detect_requests` row |

All tests pass: database 3, server 64, training 352, none skipped.

## Commits

`main..feature/final-demo-05-detection-paths` (`dfcf5b0` … Task 13 commit).

## Notable events

- Execution paused before Task 1: Postgres was not running (connection refused on 5432). The user started it.
- Task 12 paused for the user to apply migration 0007, confirmed by `alembic current` reporting `0007 (head)` before the run.
- Run outputs recorded in `progress.md`:
  - export parity: 50 images, 400 detections, 0 unmatched, drift 0.00000
  - threshold 0.8646 with validation AUC 0.6585
  - on test, the cascade avoids 286 of 2,476 server calls (11.6%) and gives up 0.0089 accuracy, 95% CI [0.0063, 0.0119]
