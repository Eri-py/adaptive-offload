# Review — Detection Paths: YOLO on Both Ends, With a Threshold Frozen on Validation

## Verdict

The implementation meets the spec, and there are no blockers. The validation/test separation is enforced in code. `tune.py` reads only the `validation` split through `store.read_records`, which filters on `split` in SQL. A test against ephemeral Postgres shows that perturbing every test row leaves the choice unchanged. `evaluate.py` has no way to accept a threshold. The server `/detect` path and the training pipeline use the same steps in the same order:
- `LetterBox(auto=False, center=True, padding_value=114)` with the same recomputed gain and pad
- the same fused float32 model with `Detect.export=True`
- `nms.non_max_suppression` with the same conf, IoU and max_det values
- `ops.scale_boxes` with the same `ratio_pad`
- a mean-confidence image score that is 0 when there are no detections

The only runtime difference is that the server runs NMS on the GPU while training moves the raw output to the CPU first. The orchestrator's one-image check found identical results.

The escalation rule is the same in both modules: an image escalates when `score < threshold` (`tune.py:65-66`, `evaluate.py:62`). There is one latent spec gap. `choose_threshold` can return a threshold of exactly 0.0, and then images with no detections would be answered locally (S1). It does not affect the frozen value (0.8646). In the findings file, every test figure is consistent with the evaluate output format, and the internal arithmetic checks out. The validation table comes from `tune`'s stdout, which is not recorded anywhere, so it cannot be traced after the fact (S3). The interpretation is honest about the CI crossing the tolerance, but it attributes the high escalation share to the AUC alone and omits the comparison with attempt 1's AUC of about 0.71 that the spec names (S2).

## Acceptance Criteria

- **Export writes a float32 model and class names in model order; verification reports matching detections and drift.** MET. `training/coco/cascade/export.py:157-187`: class names come from `model.names` in index order, and conversion has no quantization. The parity report gives 50 images, 400 detections, 0 unmatched and a drift of 0.00000 (`progress.md`, Task 4). The `.tflite` file and `detection.json` are committed.
- **A verification mismatch fails and leaves no new artifact.** MET. `export.py:97-109`: the artifact is staged, verified, then moved with `os.replace`, and the staging file is unlinked in `finally`. `require_parity` raises (`export.py:90-94`). Covered by `test_export.py`.
- **Two exports on unchanged weights produce identical outputs.** MET, with manual evidence only: the re-export was byte-identical (`progress.md`, Task 4). No automated test covers it, which is acceptable at the prototype bar.
- **`/detect` returns detections with class name, index, confidence and boxes in original pixels, plus score, model name, GFLOPs and compute_ms.** MET. `server/api/contracts/detection.py:6-26` and `server/api/services/detection/detect.py:65-114`. Non-square un-mapping is tested at `server/tests/services/detection/test_detect.py:46-61`.
- **An image where YOLOv8x finds nothing gives an empty list and a score of 0.** MET. `detect.py:105`, and `test_detect.py:64-68`.
- **A non-image body gets a client error and the server keeps running.** MET. `controller/detection.py:38-41` returns 400. `detect.py:41` maps `UnidentifiedImageError`, `OSError` and `DecompressionBombError` to `ImageDecodeError`.
- **An unreachable database still returns a successful response with only a warning.** MET. `request_log.py:71-73`, covered by `test_request_log.py` and the controller test where the logger raises.
- **The response's request id identifies the log row.** MET. `request_log.py:56-70`, and `server/tests/test_integration_detect.py`.
- **Classify and health tests still pass unchanged.** MET, with one note. The assertions of the existing classify warm-up test in `server/tests/core/test_app.py` are unchanged. Its setup had to change to stub the new detection loaders (`_stub_loaders`), which the new lifespan makes unavoidable.
- **The split is disjoint, has no empty images and is identical across runs.** MET. `training/coco/cascade/split.py:10-22` and `test_split.py`. I re-ran it against the real annotations: 2,476 validation and 2,476 test images, none without ground truth.
- **The phone model's records come from the exported artifact.** MET. `predictions.py:115-123` loads the committed `.tflite` through `litert_torch.load`, never the `.pt` weights.
- **Tuning reads only validation, and the threshold is the fewest-escalation one within 0.01 of always-server.** MET. `tune.py:98-100` and `tune.py:44-79`. The perturbed-test-rows test is at `test_tune.py:102-118`. The threshold-of-0 edge case is covered in S1.
- **The threshold, seed and date are in committed config, and the AUC is reported.** MET. `app/assets/models/detection.json` has the `cascade` block: `threshold` 0.8646348714828491, `split_seed` 42, `chosen_on` 2026-12-06 and `validation_auc` 0.6585.
- **The test step reports three policies with CIs, escalation share, calls avoided and accuracy given up, using the frozen threshold, in one MLflow run.** MET. `evaluate.py:54-77`, `85-120` and `137-164`.
- **Two test runs give identical reports.** MET. There are no timestamps in the output (`evaluate.py:85-120`), and `progress.md` (Task 12) reports a clean diff between two runs.
- **The findings file states the separation, the blind spot and the AUC, and every figure comes from run output.** MET in spirit, with notes. The separation, blind spot and AUC are stated (`findings/detection-cascade.md:13-18`, `58-63`, `33`). The literal criterion says every figure comes from the test step's output. That does not hold for the validation table (from `tune`), the GFLOPs or the parity figures (from `export`). The plan widened the rule to "run output", and the parity line says where it comes from. The GFLOPs line does not (N3), and the validation figures are not persisted anywhere (S3).
- **There are 24 samples, all from the test half, each with ground truth, roughly half above the threshold, chosen without accuracy.** MET. I checked that all 24 `samples.json` ids are in the test half, none are in validation, each has at least one ground-truth box, and every JPEG is byte-identical to its COCO original. `samples.py:114` slices the records to `image_id` and the phone score before selection, and `select_samples` takes no accuracy argument. I could not check the 12/12 split around the threshold without the database, but the code (`samples.py:46-57`) guarantees it unless one side is short.

## Scope

The diff matches the plan's Files Changed table. These files are outside the table, and each one is justified and recorded in `progress.md` or `learnings.md`:
- `database/tests/common/test_detection_migration.py` and the extension to `database/tests/common/test_models.py`: guards that the migration matches the models.
- `server/tests/core/test_app.py` and `server/tests/core/test_wiring.py`: needed because the lifespan now loads the detection model, plus coverage for the new route and provider.
- `DETECTION_CONFIG_PATH` and `SAMPLES_DIR` in `training/coco/cascade/config.py`.

There is no scope drift into app code. The untracked spec 06 files were ignored, as instructed.

## Blockers

None.

## Suggestions

#### S1 — The tuner can freeze a threshold of 0, which answers no-detection images locally

- **File:** `training/coco/cascade/tune.py:63-70`
- **Issue:** The candidates are `np.unique(scores)` plus one value above the maximum. When any validation image has no detections, `values[0] == 0.0`. If escalating nothing qualifies, `_pick` returns that candidate, and the rule `score >= 0.0` then keeps every empty result local. That contradicts the spec's "a result with no detections always counts as unconfident". `evaluate.py:62` and the phone (spec 06) would apply that rule faithfully. `test_evaluate.py:44-52` even uses `threshold=0.0` as its "escalate nothing" case. The frozen value (0.8646) is not affected.
- **Fix:** Restrict the candidates to `values > 0` before appending the escalate-everything value, with `escalated` built from the matching `first_index` entries. Add a `threshold > 0` assertion in `detection_config.write_cascade`, or in `evaluate.evaluate`, so a 0 can never be frozen or scored. Add a tune test: a frame where the phone is always within tolerance and some images score 0 must still escalate those images.
- **Decision:** Accepted — addressed in "Address S1: never freeze a threshold of 0"

#### S2 — The findings interpretation leaves out attempt 1's AUC and gives the AUC too much of the blame

- **File:** `findings/detection-cascade.md:35-37`, `53-54`
- **Issue:** The spec asks for the AUC because "attempt 1 measured this at about 0.71". The file reports 0.6585 without that comparison or a reason for the drop: the square letterbox, the TFLite phone records and the excluded empty images all differ from attempt 1. It also says the high escalation share and the small saving are "because" of, or "bounded by", the weak score. The 0.16 gap between always-local and always-server, against a 0.01 tolerance, bounds them at least as much. That sentence is an untested causal claim.
- **Fix:** Add one line that sets 0.6585 beside attempt 1's ~0.71 and names the pipeline differences as possible causes, without asserting which one. Rephrase both sentences so the saving is limited by the phone/server accuracy gap and the score's ranking quality together.
- **Decision:** Accepted — addressed in "Address S2: compare the AUC with attempt 1 and soften the causal wording"

#### S3 — The validation figures in the findings come from tune output that is not saved anywhere

- **File:** `training/coco/cascade/tune.py:118-132`; `findings/detection-cascade.md:26-33`
- **Issue:** `tune` only prints its report. The validation escalation share, the three accuracies and the image count in the findings cannot be traced after the run. `progress.md` kept only the threshold and the AUC, and tune logs no MLflow run, while `evaluate` does. The figures are internally consistent: 0.8914 × 2476 = 2207 escalated, and 0.7761 ≥ 0.7860 − 0.01. I could not check them against a record.
- **Fix:** Log one MLflow run from `tune.main`, under the same `detection-cascade` experiment, with the `Choice` fields as metrics. Alternatively, write the `Choice` summary into the `cascade` block next to `validation_auc`.
- **Decision:** Accepted — addressed in "Address S3: record the validation figures in MLflow"

#### S4 — Nothing checks that the committed `detection.json` settings match `config.py`

- **File:** `training/coco/cascade/pipeline.py:17-23`; `server/api/services/detection/model.py:41-54`
- **Issue:** The training pipeline reads its settings from `config.py` constants, while the server (and later the phone) reads `detection.json`. Today they agree because the export step wrote the JSON from `config.py`. If either one is edited by hand, the server and the training paths would diverge silently. That is the "pipelines identical" property the spec depends on.
- **Fix:** Add a training test that loads the committed `app/assets/models/detection.json` through `detection_config.read` and asserts that `input_size`, `conf_threshold`, `iou_threshold`, `max_detections` and `pad_value` equal the `config.py` constants, and that there are 80 class names.
- **Decision:** Accepted — addressed in "Address S4: check detection.json against config.py"

## Nitpicks

#### N1 — `predictions.py` imports a private helper from `export.py`

- **File:** `training/coco/cascade/predictions.py:24`
- **Issue:** `_load_for_export` is imported across modules and is now the shared fused-model loader for both export and predictions. `learnings.md` flags it as a follow-up.
- **Fix:** Rename it to `load_fused_model`, or something similar, as a public function in `export.py`, or move it to `pipeline.py`.
- **Decision:** Accepted — addressed in "Address N1: make the fused-model loader public"

#### N2 — The parity drift is printed with too few decimals to show its size

- **File:** `training/coco/cascade/export.py:48`
- **Issue:** `{max_score_drift:.5f}` prints `0.00000`, so readers cannot tell whether the drift is exactly zero or around 1e-6. The spec asks for the drift to be "reported as a figure".
- **Fix:** Use `{self.max_score_drift:.2e}`, and update the parity line in the findings file the next time the export runs.
- **Decision:** Accepted — addressed in "Address N2: print the parity drift in scientific notation"

#### N3 — The findings header says every figure comes from the four commands, but the GFLOPs do not

- **File:** `findings/detection-cascade.md:5-7`, `22`
- **Issue:** The GFLOPs figures come from the export step, through `detection.json`, but only the parity bullet says it comes from the export step.
- **Fix:** Add "(from `detection.json`, written by `python -m coco.cascade.export`)" to the Cost line, or soften the header sentence.
- **Decision:** Accepted — addressed in "Address N3: say where the GFLOPs figures come from"

#### N4 — EXIF orientation is ignored on both paths

- **File:** `server/api/services/detection/detect.py:38-43`
- **Issue:** Decoding uses `Image.open(...).convert("RGB")` without `ImageOps.exif_transpose`, and so does training, which keeps the two consistent. A phone JPEG with an EXIF rotation tag would be detected on the raw sensor orientation, and its boxes would not line up with an upright display.
- **Fix:** Leave the server as it is, since it matches training. In spec 06, make sure the app sends pixels that are already upright (no orientation tag), or draws boxes in the raw orientation.
- **Decision:** Declined — the server correctly matches training; orientation is handled in spec 06's capture path, which sends upright pixels.

## Tests

**Added:**
- unit tests for the pipeline, split, `detection.json` I/O, export parity, predictions, tune, evaluate, samples, and the server detect/model/controller/app wiring
- ephemeral-Postgres tests for the store, the tune loader, the request log, the `/detect` integration path, the migration and the models

I ran `training/tests/coco/cascade` (50 passed) and the server detection, controller, core and integration-detect tests (24 passed). Postgres was already up, and I started nothing.

The tests that matter most for research correctness are present:
- the split is disjoint, deterministic and has no empty images
- the tune loader ignores test rows
- `evaluate` cannot take a threshold
- the sample selection never sees accuracy

**Gaps:**
- No test pins the no-detection → escalate rule at the tuner boundary (S1). `test_evaluate.py:44-52` encodes the opposite behaviour at threshold 0.
- No cross-module test checks that `evaluate(frame, choose_threshold(frame).threshold).cascade.mean == choice.cascade_accuracy`. That single test would lock the "strict less-than" convention shared by tune and evaluate, which `learnings.md` (Task 7) says must stay in step. It is cheap to add alongside S1.
- The server and training pipelines are duplicated by design, with stub tests on each side, but no shared golden case. The only cross-check against real weights was a manual one-image comparison (`progress.md`, Task 9). S4 covers the config half of that risk.
- `load_detection_model` is tested only for its no-CUDA error, which is acceptable at the prototype bar.

## Recommended Decisions

- **S1** — Accept — This is a real gap against an explicit spec rule. The fix is a few lines, and the frozen threshold does not change.
- **S2** — Accept — The spec names the 0.71 comparison. Correcting the causal wording keeps the A8 write-up honest.
- **S3** — Accept — It makes the validation table traceable, matches how `evaluate` already logs, and costs about five lines.
- **S4** — Accept — One cheap test guards the "defined once, identical pipelines" property that the whole comparison rests on.
- **N1** — Accept — It is a trivial rename, already flagged in `learnings.md`.
- **N2** — Accept — It is a one-character format change, and it makes the drift a meaningful figure.
- **N3** — Accept — It is a one-line wording fix in a file the report draws on.
- **N4** — Decline — The server correctly matches training. Orientation belongs in spec 06's capture path, not here.
