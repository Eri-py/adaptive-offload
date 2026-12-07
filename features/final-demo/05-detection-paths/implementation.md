# Detection Paths — Implementation Plan

## Summary

Builds the detection layer the new app (spec 06) sits on: a `/detect` endpoint
running YOLOv8x, a float32 YOLOv8n exported for the phone, a COCO val2017 split
into validation and test halves, per-image records for both models, a cascade
threshold tuned on validation only and frozen into a committed config, a
one-shot test evaluation written to `findings/detection-cascade.md`, and 24
bundled sample photos with ground truth.

## Approach & Key Decisions

- **One committed config file is the single source of the shared settings.**
  `training/coco/cascade/config.py` defines input size 640, confidence floor
  0.25, NMS IoU 0.7 and max 300 detections (ultralytics' predict defaults, which
  attempt 1 ran under). The export step writes them, the class names and both
  models' GFLOPs into `app/assets/models/detection.json`, and the tuning step
  adds the frozen `cascade` block. The server reads that same file at startup,
  following the precedent of `cub200-species.json`. The phone (spec 06) reads it
  too, so no setting is repeated by hand.
- **Square letterbox and our own postprocess on both ends, not `model.predict`.**
  Ultralytics' predictor letterboxes `.pt` models to a *rectangular* shape, which
  a fixed-shape TFLite model cannot do, so the two paths would differ in
  preprocessing. Both the server and the training code use ultralytics' own ops
  (`LetterBox(auto=False)`, `non_max_suppression`, `scale_boxes`) around a bare
  forward pass, which also gives the server a forward-pass-only timing. Server and
  training each hold a thin wrapper over those ops, because `server/` must not
  import `training/` (coding guidelines, repo layout). This is a small, deliberate
  duplication, with tests on each side.
- **The export uses `litert_torch.convert` in the shared venv, as `birds/export.py`
  does.** The output is the raw head, shape (1, 84, 8400); there is no NMS in the
  graph, so the phone runs the same postprocess. If conversion fails, the fallback
  is the throwaway-venv ultralytics exporter documented in
  `training/export_tflite_model.py`, held to the same parity gate. The artifact
  is written to staging and moved into place only after parity passes.
- **Records live in Postgres** (`detection_predictions`, migration 0007, with
  `detect_requests` for the endpoint's log), following the birds
  `bird_predictions` pattern. Per CLAUDE.md, the user applies the migration and
  runs Postgres. Tests use the ephemeral-test-DB fixture. Steps that need the
  real database (Task 11) stop and ask.
- **New code lives under `training/coco/cascade/`.** It is attempt 1's dataset
  and models, so it belongs with COCO. Entry points run as `python -m
  coco.cascade.<step>`, like the birds steps, not as registered datagen CLIs (the
  two-tool limit). Scoring and ground-truth parsing reuse
  `coco.datagen.simulate.inference.score_accuracy` and `ground_truth.load_ground_truth`.
  Bootstrap intervals reuse `shared.routing.bootstrap_mean_difference`.

## Out of Scope

- All app code: screens, the phone-side pipeline, the cascade routing, the explainer and the summary (spec 06).
- Analysing phone-session scan records and the remaining birds figures (spec 07).
- Quantization, fine-tuning, any other model, and a learned confidence score.
- Removing the classify endpoint or the birds assets.
- Changing `/health`.

## Dependencies and Configuration

- `server/pyproject.toml`: add `ultralytics` (already in `training/`'s deps and the shared venv).
- New env vars, with repo-relative defaults in `server/api/core/config.py`:
  `DETECTION_WEIGHTS` (default `training/models/yolov8x.pt`) and
  `DETECTION_CONFIG` (default `app/assets/models/detection.json`).
- Migration `0007`: creates `detection_predictions` and `detect_requests`. The user runs it.
- Data already on disk: `training/data/coco/val2017/` (5,000 images) and `training/data/coco/annotations/instances_val2017.json`.

## Files Changed

| Path | Action | Purpose | Why |
|------|--------|---------|-----|
| `database/common/models.py` | edit | `DetectionPrediction`, `DetectRequest` models | Shared DB layer owns tables |
| `database/migrations/versions/0007_create_detection_tables.py` | add | Creates both tables | Schema changes go through Alembic |
| `training/coco/cascade/__init__.py` | add | Package | New concern under attempt 1 |
| `training/coco/cascade/config.py` | add | Shared settings, paths, seed, tolerance | Defined once |
| `training/coco/cascade/pipeline.py` | add | Letterbox, postprocess, image score, `Detection` type | Same pipeline for both models |
| `training/coco/cascade/split.py` | add | Validation/test split by image | Guideline: split enforced by a helper |
| `training/coco/cascade/detection_config.py` | add | Read/write `detection.json` | One writer for the shared file |
| `training/coco/cascade/export.py` | add | YOLOv8n → TFLite, parity gate, config write | Phone artifact |
| `training/coco/cascade/store.py` | add | Write/read `detection_predictions` | Mirrors `birds/evaluation/store.py` |
| `training/coco/cascade/predictions.py` | add | Per-image records for both models | Tuning/eval without re-running inference |
| `training/coco/cascade/tune.py` | add | Validation-only threshold + AUC, freezes it | Prof deduction: no test-picked thresholds |
| `training/coco/cascade/evaluate.py` | add | One-shot test report + MLflow run | Reads frozen value only |
| `training/coco/cascade/samples.py` | add | Pick and bundle 24 test photos + ground truth | Demo set |
| `training/tests/coco/cascade/` (`__init__.py`, `test_pipeline.py`, `test_split.py`, `test_detection_config.py`, `test_export.py`, `test_store.py`, `test_predictions.py`, `test_tune.py`, `test_evaluate.py`, `test_samples.py`) | add | Tests | Testing bar: split, logging, routing |
| `app/assets/models/yolov8n.tflite` | add | Phone model | Committed so EAS uploads it |
| `app/assets/models/detection.json` | add | Shared settings, names, GFLOPs, frozen threshold | Read by server and phone |
| `app/assets/coco-samples/*.jpg`, `app/assets/coco-samples/samples.json` | add | 24 photos + ground truth | In-app scoring |
| `findings/detection-cascade.md` | add | Test results | Findings convention |
| `server/pyproject.toml` | edit | Add `ultralytics` | Server loads YOLOv8x |
| `server/api/core/config.py` | edit | `detection_weights`, `detection_config` settings | Paths are configuration |
| `server/api/core/app.py` | edit | Load YOLOv8x + config at startup, warm up, register router | Load once |
| `server/api/services/detection/__init__.py` | add | Package | Domain grouping |
| `server/api/services/detection/model.py` | add | Load YOLOv8x (CUDA required), load config | Mirrors classification/model.py |
| `server/api/services/detection/detect.py` | add | Letterbox, timed forward, NMS, rescale, image score | Inference logic in services |
| `server/api/services/detection/request_log.py` | add | Best-effort `detect_requests` logging | Mirrors classify logging |
| `server/api/contracts/detection.py` | add | `DetectResponse`, `DetectedObject` | Pydantic contracts |
| `server/api/controller/detection.py` | add | `POST /detect` | Thin handler |
| `server/api/dependencies/providers.py` | edit | Detection model/config/logger providers | DI, test overrides |
| `server/tests/services/detection/` (`__init__.py`, `test_detect.py`, `test_model.py`, `test_request_log.py`) | add | Service tests | Mirrors source |
| `server/tests/controller/test_detection.py` | add | Controller tests with stubs | |
| `server/tests/test_integration_detect.py` | add | End-to-end with ephemeral DB | Boundary wiring |
| `server/tests/conftest.py` | edit | Stub detection state for the shared `app` fixture | Existing tests keep passing |

## Tasks

### Task 1 — Detection tables

- **Objective:** Add the two tables the rest of the plan writes to.
- **Files:** `database/common/models.py`, `database/migrations/versions/0007_create_detection_tables.py`
- **Details:**
  - `DetectionPrediction` (`detection_predictions`), with primary key (`dataset`, `image_id`, `model_name`) and these columns:
    - `split`
    - `detections` (JSONB list of `{class_index, class_name, confidence, box:[x1,y1,x2,y2]}` in original-image pixels)
    - `image_score` (float)
    - `accuracy` (float)
    - `num_ground_truth` (int)
    - `compute_ms` (float)
    - `computed_at`
  - `DetectRequest` (`detect_requests`), mirroring `ClassifyRequest`, with these columns:
    - `id` (str PK)
    - `requested_at`
    - `payload_bytes`
    - `image_width`
    - `image_height`
    - `num_detections`
    - `image_score`
    - `compute_ms`
    - `total_ms`
  - The migration's `down_revision` is `"0006"`; its docstring follows 0005's style, saying it is not applied by the agent. Do not run it.
- **Success criteria:**
  - Models and migration columns match exactly.
  - `cd database && ruff check . && mypy . && pytest` passes.

### Task 2 — Shared settings, pipeline and split

- **Objective:** The pure building blocks every later training step uses.
- **Files:** `training/coco/cascade/{__init__,config,pipeline,split}.py`, `training/tests/coco/cascade/{__init__,test_pipeline,test_split}.py`
- **Details:**
  - `config.py`:
    - `INPUT_SIZE=640`, `CONF_THRESHOLD=0.25`, `IOU_THRESHOLD=0.7`, `MAX_DETECTIONS=300`, `PAD_VALUE=114`
    - `SPLIT_SEED=42`, `ACCURACY_TOLERANCE=0.01`, `NUM_SAMPLES=24`, `DATASET_NAME="coco_val2017"`
    - model names `"yolov8n"` (phone) and `"yolov8x"` (server)
    - paths to the weights (`training/models/`), the COCO images and annotations (`training/data/coco/`) and the app assets dir
  - `pipeline.py`:
    - `letterbox(image_rgb) -> (tensor 1x3x640x640 float in [0,1], ratio/pad)` using `ultralytics.data.augment.LetterBox(new_shape=640, auto=False)`.
    - `postprocess(raw (1,84,8400), original_hw, ratio_pad, names) -> list[Detection]` using `ultralytics.utils.ops.non_max_suppression` with the config values, then `scale_boxes` back to original pixels.
    - `image_score(detections)`: the mean confidence, 0.0 when empty.
    - `to_boxes(detections)`: converts to `coco.datagen.simulate.ground_truth.Box` for `score_accuracy`.
  - `split.py`:
    - `split_images(ground_truth: dict[int, list[Box]], seed) -> (validation_ids, test_ids)`: keeps only ids with at least one box, sorts them, does a seeded shuffle, and halves them.
    - Raises if the two halves overlap (enforced, not by convention).
- **Success criteria:**
  - Tests cover:
    - letterbox output shape, and the round-trip of a box through letterbox → `scale_boxes`
    - `postprocess` on a synthetic raw tensor: below-floor boxes dropped, overlapping same-class boxes suppressed
    - `image_score` returns 0 for an empty list and the mean otherwise
    - the split is disjoint, excludes empty images, and is identical across two calls
  - `cd training && ruff check . && mypy . && pytest tests/coco/cascade` passes.

### Task 3 — `detection.json` reader/writer

- **Objective:** One module that owns the shared config file.
- **Files:** `training/coco/cascade/detection_config.py`, `training/tests/coco/cascade/test_detection_config.py`
- **Details:**
  - `write_settings(path, class_names, gflops: dict[str, float])` writes:
    - `input_size`, `conf_threshold`, `iou_threshold`, `max_detections`, `pad_value`, `input_layout: "NCHW"`, `input_range: [0,1]`
    - `class_names`
    - `models: {yolov8n: {gflops}, yolov8x: {gflops}}`
    - It preserves an existing `cascade` block.
  - `write_cascade(path, threshold, split_seed, tolerance, chosen_on: date, validation_auc)` writes the `cascade` block: `threshold`, `rule: "answer locally when image_score >= threshold"`, `objective`, `tolerance`, `split_seed`, `chosen_on`, `validation_auc`. It leaves settings untouched.
  - `read(path)` returns a typed structure.
  - Output is deterministic: sorted keys, stable float formatting.
- **Success criteria:**
  - Tests show:
    - settings and cascade writes don't clobber each other
    - writing the same input twice gives identical bytes
    - `read` round-trips

### Task 4 — Export YOLOv8n with a parity gate

- **Objective:** Produce and commit `app/assets/models/yolov8n.tflite` and the settings half of `detection.json`.
- **Files:** `training/coco/cascade/export.py`, `training/tests/coco/cascade/test_export.py`, `app/assets/models/yolov8n.tflite`, `app/assets/models/detection.json`
- **Details:**
  - Follow `training/birds/export.py`'s shape:
    - a deferred `import litert_torch`
    - a staging path, re-loading the staged file to verify what ships
    - a `ParityError`
  - Load `YOLO(weights).model`, call `fuse()` and `eval()`, and set the `Detect` head's `export=True` so the output is the raw (1,84,8400).
  - Convert with a (1,3,640,640) example and keep float32.
  - **Parity:**
    - Take the first 50 validation-half images from `split.py`.
    - Run both the PyTorch model and the TFLite model through `pipeline.letterbox` and `pipeline.postprocess`.
    - Pass only if every detection with confidence ≥ 0.30 from either model has a same-class match at IoU ≥ 0.9 in the other's output, and the worst `image_score` drift is ≤ 0.01.
    - Report the counts and the worst drift.
  - GFLOPs for both models come from `ultralytics.utils.torch_utils.get_flops(model, imgsz=640)`. Class names come from the model's `names`, in index order.
  - The `.tflite` file and `detection.json` (via `detection_config.write_settings`) are moved into place only after parity passes.
  - `main()` runs on CPU. Running it is part of this task: it needs only the COCO images on disk, not the DB.
  - If `litert_torch.convert` cannot convert the model, stop and report rather than improvising. The documented fallback is the throwaway-venv exporter in `training/export_tflite_model.py` (`nms=False`), held to the same parity gate.
- **Success criteria:**
  - Unit tests cover the parity comparison on synthetic detection lists (pass, class mismatch, low IoU, drift over tolerance), and show that a failed gate leaves no artifact in the destination.
  - `python -m coco.cascade.export` succeeds. Record its parity report in the task's progress notes.
  - Re-running the export produces a model with identical outputs on one fixed image.
  - Both artifacts are committed.

### Task 5 — Per-image records

- **Objective:** Record both models' detections, score, accuracy and compute time per image, for both halves.
- **Files:** `training/coco/cascade/store.py`, `training/coco/cascade/predictions.py`, `training/tests/coco/cascade/test_store.py`, `training/tests/coco/cascade/test_predictions.py`
- **Details:**
  - `store.write_records(engine, dataset, split, model_name, records)` replaces the rows for exactly that (dataset, split, model). `read_records(engine, split)` returns a DataFrame with one row per image and per-model columns.
  - `predictions.py` runs:
    - `yolov8x` with PyTorch on CUDA (fail clearly without CUDA)
    - `yolov8n` from the **committed `.tflite`** via `litert_torch.load` on CPU, never the PyTorch weights
  - Each image goes through `pipeline`, is scored with `score_accuracy` against the ground truth loaded by `load_ground_truth`, and has its forward pass timed.
  - The phone model's `compute_ms` is a desktop CPU figure and is not used by any later step.
  - Fail before any write if the `.tflite` file, the weights or the COCO data are missing, naming the command that produces them.
- **Success criteria:**
  - `test_store.py` uses the ephemeral-Postgres fixture (`database/common/testing.py`) and checks that a rewrite replaces only its own (split, model) rows.
  - `test_predictions.py` uses an injected stub runner and checks that the records carry the stub's detections, score and accuracy.
  - Do not run `main()` here (needs migration 0007 and the real DB; see Task 11).

### Task 6 — Tune the threshold on validation

- **Objective:** Choose and freeze the cascade threshold from validation records alone.
- **Files:** `training/coco/cascade/tune.py`, `training/tests/coco/cascade/test_tune.py`
- **Details:**
  - `choose_threshold(validation: DataFrame, tolerance) -> Choice` is a pure function that takes only validation rows.
  - Candidates are each distinct `yolov8n` `image_score` value, plus a value above the maximum (escalate everything).
  - For a candidate `t`:
    - Images with score ≥ `t` keep the phone's accuracy; the rest take the server's.
    - The escalation share is the fraction with score < `t`.
  - Pick the minimum escalation share with cascade accuracy ≥ server accuracy − tolerance. Ties go to the higher `t`.
  - Report the following, computed on validation only:
    - accuracy of always-local, always-server and the cascade
    - escalation share
    - ROC AUC of `image_score` against the label "phone accuracy ≥ server accuracy"
  - `main()` reads validation records from the DB, calls `choose_threshold`, writes the `cascade` block via `detection_config.write_cascade`, and prints the report.
- **Success criteria:**
  - Tests cover:
    - a hand-built frame with a known answer
    - the tie-break
    - escalate-everything always qualifies
    - building the inputs never touches test rows: calling `main`'s loader with a DB holding perturbed test rows yields the same threshold, using the ephemeral DB
  - Do not run `main()` here (Task 11).

### Task 7 — Score the frozen threshold on test

- **Objective:** A one-shot test report that cannot choose its own threshold.
- **Files:** `training/coco/cascade/evaluate.py`, `training/tests/coco/cascade/test_evaluate.py`
- **Details:**
  - `evaluate(test: DataFrame, threshold) -> Report` reports:
    - mean accuracy for always-local, always-server and the cascade, each with a 95% bootstrap interval over images
    - escalation share and server calls avoided (count and share)
    - accuracy given up vs. always-server, with its interval via `shared.routing.bootstrap_mean_difference`
  - `main()` takes no threshold argument. It reads the threshold from `detection.json`, loads the test records, and prints markdown tables.
  - It logs one MLflow run via `shared.tracking.run(...)` and `log_metrics`, with params for the threshold, seed, `chosen_on`, image counts and the settings.
- **Success criteria:**
  - Tests check the policy math on a hand-built frame and show that two `evaluate` calls produce identical reports.
  - `main` exposes no CLI option for the threshold.

### Task 8 — Bundle the sample photos

- **Objective:** Pick 24 test-half photos without looking at accuracy and bundle them with ground truth.
- **Files:** `training/coco/cascade/samples.py`, `training/tests/coco/cascade/test_samples.py`
- **Details:**
  - `select_samples(image_ids, phone_scores: dict[int, float], threshold, n=24, seed) -> list[int]`. The signature carries no accuracy, by design.
  - Use a seeded draw of n/2 from scores ≥ threshold and n/2 from below. If one side is short, fill from the other and print that it did.
  - `main()` does three things:
    - reads test ids, phone `image_score`s and the frozen threshold
    - copies the original JPEGs unmodified to `app/assets/coco-samples/`
    - writes `samples.json`: `[{file, image_id, width, height, ground_truth:[{class_name, box}]}]`
  - Ground-truth class names must match `detection.json`'s `class_names` vocabulary. Fail if any doesn't.
- **Success criteria:**
  - Tests check:
    - only the given test ids are chosen
    - the split around the threshold is as stated
    - the result is deterministic
    - the class-vocabulary check fails on an unknown name

### Task 9 — Server detection service

- **Objective:** Load YOLOv8x once and detect on one image with forward-pass timing.
- **Files:**
  - `server/pyproject.toml`
  - `server/api/core/config.py`
  - `server/api/services/detection/{__init__,model,detect}.py`
  - `server/tests/services/detection/{__init__,test_model,test_detect}.py`
- **Details:**
  - Settings gain `detection_weights` and `detection_config` (env-overridable, defaults per Dependencies).
  - `model.load_detection_model(path)`:
    - raises with a clear error if CUDA is unavailable, as `classification/model.py` does
    - loads `YOLO(path).model`, fuses it, sets eval mode and float32
  - `model.load_detection_config(path)` reads the shared settings, class names and GFLOPs from `detection.json`.
  - `detect.detect(model, config, image_bytes, device) -> DetectionResult` does the following:
    - decodes with PIL, raising `ImageDecodeError` (reuse the classification one) on failure
    - letterboxes with `LetterBox(new_shape=input_size, auto=False)`
    - times the forward pass synced on both sides, as `classify.py` does
    - applies `non_max_suppression` with the config values and `scale_boxes` to original pixels
    - returns detections, the image score (mean, 0 if none), `compute_ms`, model name, GFLOPs and the image size
  - Stay a thin wrapper over the same ultralytics ops the training pipeline uses.
- **Success criteria:**
  - Tests use a stub `nn.Module` returning a crafted (1,84,8400) tensor and check:
    - boxes come back in original-image pixels for a non-square image
    - an empty result gives a score of 0
    - undecodable bytes raise `ImageDecodeError`
  - `test_model.py` checks the no-CUDA error (monkeypatched).
  - `cd server && ruff check . && mypy . && pytest` passes.

### Task 10 — `/detect` endpoint, logging and startup wiring

- **Objective:** Expose detection over HTTP and log each request best-effort.
- **Files:**
  - `server/api/contracts/detection.py`
  - `server/api/controller/detection.py`
  - `server/api/services/detection/request_log.py`
  - `server/api/dependencies/providers.py`
  - `server/api/core/app.py`
  - `server/tests/conftest.py`
  - `server/tests/controller/test_detection.py`
  - `server/tests/services/detection/test_request_log.py`
- **Details:**
  - The contract is `DetectResponse`, with these fields:
    - `detections: list[DetectedObject{class_index, class_name, confidence, box: [x1,y1,x2,y2]}]`
    - `image_score`, `model_name`, `gflops`, `compute_ms`, `image_width`, `image_height`, `request_id: str | None`
  - The controller mirrors `classification.py`:
    - `get_request_start` must be the first dependency
    - the raw body comes in, and a decode failure returns 400
    - it calls `detect`, then the logger, then shapes the response
  - `request_log.log_detect_request` mirrors `classification/request_log.py`: it writes a `DetectRequest`, swallows any failure as a warning, and returns the row id or None.
  - New providers: `get_detection_model` (503 if not loaded), `get_detection_config`, `get_detection_device`, `get_detect_logger`.
  - `app.py` lifespan also loads the detection model and config, does one warm-up forward pass at 640, and includes the router.
  - `conftest.py`'s test app gets stubs for the detection state so existing tests are untouched.
  - Classify and health stay unchanged.
- **Success criteria:**
  - Controller tests with stubs check:
    - the response fields
    - 400 on a non-image body
    - 503 when the model is not loaded
    - a logger raising doesn't break the response
  - `test_request_log.py` (ephemeral DB) shows the returned id matches the written row.
  - All existing server tests still pass.

### Task 11 — Integration: `/detect` end to end

- **Objective:** Verify the wired endpoint with a real JPEG and a real log row.
- **Files:** `server/tests/test_integration_detect.py`
- **Details:** Mirror `test_integration_classify.py`:
  - bind the logger to the ephemeral Postgres engine through a dependency override
  - post a real non-square JPEG to a stubbed-model app
  - check that exactly one `detect_requests` row is written, whose id equals the response's `request_id`, and whose `payload_bytes` equals the body length
- **Success criteria:** The test passes alongside the existing integration tests.

### Task 12 — Produce the records, threshold, test report and samples (needs the user)

- **Objective:** Run the training steps against the real database and commit their outputs.
- **Files:** `app/assets/models/detection.json` (cascade block), `app/assets/coco-samples/*`, `findings/detection-cascade.md`
- **Details:**
  - **Stop and ask the user** to confirm Postgres is running and migration 0007 is applied (CLAUDE.md: never start infrastructure or run migrations yourself).
  - Then, from `training/`, run in order:
    1. `python -m coco.cascade.predictions`
    2. `python -m coco.cascade.tune`
    3. `python -m coco.cascade.evaluate`
    4. `python -m coco.cascade.samples`
  - Write `findings/detection-cascade.md` from the printed output only. It must state:
    - the validation/test separation, with the chosen threshold, `chosen_on`, seed and tolerance
    - the validation AUC
    - the test tables
    - the scoring metric's false-positive blind spot
    - that the phone model's records come from the exported float32 TFLite on desktop, so on-device decoding drift (`findings/birds.md`) is not yet included
    - a "Regenerating this section" block listing the four commands
  - Run `evaluate` twice and diff the output to confirm it's deterministic.
- **Success criteria:**
  - `detection.json` holds the `cascade` block.
  - 24 samples plus `samples.json` are committed.
  - The findings file exists and every figure in it appears in the run output.

### Task 13 — Regression test run

- **Objective:** Run every test that exercises code added or modified in this plan, and confirm all pass.
- **Files:** none changed
- **Success criteria:**
  - `cd database && pytest`, `cd server && ruff check . && mypy . && pytest`, `cd training && ruff check . && mypy . && pytest` all pass. The 9 pre-existing `training/coco` mypy errors are allowed, with no new ones.
