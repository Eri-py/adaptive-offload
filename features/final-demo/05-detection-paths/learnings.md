# Learnings — Detection Paths

## Task 1 — Detection tables

- An unattached `sa.PrimaryKeyConstraint` has empty `.columns`; to compare a migration's PK with a model's, build a throwaway `sa.Table(name, MetaData(), *items)` from the mocked `op.create_table` args. Guard lives in `database/tests/common/test_detection_migration.py`.
- `JSONB` columns: model uses `sqlalchemy.dialects.postgresql.JSONB` and the migration `postgresql.JSONB()`; types match by class.
- `test_models.py` round-trip renamed `all_tables` and extended with both new tables (ScanRecord still not covered there).

## Task 2 — Shared settings, pipeline and split

- In ultralytics 8.4.82 `non_max_suppression` lives in `ultralytics.utils.nms`, not `ultralytics.utils.ops` (which still has `scale_boxes`). `LetterBox.__call__(image=...)` is typed as returning `dict | ndarray`, so `letterbox` asserts the ndarray.
- `LetterBox` does not return its gain/pad, so `letterbox` recomputes them with the same formula (`round((640 - round(size*gain))/2 - 0.1)`); the round-trip test guards that they agree with `scale_boxes`.
- Test overlap guard by monkeypatching `random.Random` with a rigged shuffle (the halving itself can never overlap on unique ids).
- `scale_boxes` is typed as returning `Tensor | ndarray`; wrap in `torch.as_tensor` in tests.

## Task 3 — detection.json reader/writer

- Both writers load the existing file as a raw dict and update only their own keys, so each preserves the other block; output is `json.dumps(indent=2, sort_keys=True)` plus trailing newline, which makes rewrites byte-identical.
- `write_settings` takes its values from `coco.cascade.config` (only `class_names` and `gflops` are arguments); `gflops` must contain the phone and server model names. Added `DETECTION_CONFIG_PATH` to `config.py`.

## Task 4 — YOLOv8n export
- `litert_torch.convert` handled the fused YOLOv8n with `Detect.export = True` directly (float32, ~5s convert, ~15s whole run on CPU); no fallback needed.
- Import YOLO from `ultralytics.models` (not `ultralytics`) to avoid the mypy attr-defined error; `YOLO(...).model` is typed `Tensor | Module | str | None`, so `cast(Any, ...)`.
- `get_flops` is untyped (needs `# type: ignore[no-untyped-call]`); it returns 8.86 (v8n) / 258.54 (v8x) GFLOPs at imgsz=640, matching published 8.7 / 257.8 closely.
- The deferred `litert_torch` import only needs the `import-untyped` ignore once; mypy flags the second as unused.
- Re-running the export gives a byte-identical .tflite, so output determinism is trivially satisfied.
- `publish_model(edge_model, path, verify)` takes the verifier as a callable so the "failed gate leaves nothing" behaviour is testable without litert_torch.

## Task 5 — Per-image records

- `read_records` pivots the long table to one row per image with `<model>_detections/_image_score/_accuracy/_compute_ms`, using an inner join across models so a half-written model drops those images rather than yielding NaNs. It reads only `config.DATASET_NAME`.
- `predict_images` takes an injected `Runner` (tensor -> raw (1,84,8400)), so tests use a stub tensor with one anchor set and a generated black 640x640 JPEG; no weights or CUDA needed. Letterbox on a 640x640 image is the identity, so stub box coordinates equal original-image pixels.
- `_require_inputs` checks all files and CUDA before any model loads or DB write. `main()` was not run (needs migration 0007 and the real DB; Task 11).
- `predictions.py` imports the private `_load_for_export` from `export.py`; promote it to a public name if a later task touches export.py.

## Task 6 — Threshold tuning

- `choose_threshold` is a prefix-sum sweep over images sorted by phone score: escalating the k lowest-scoring images costs `server_prefix[k] + (phone_total - phone_prefix[k])`. Distinct scores map to `np.unique(..., return_index=True)`, so duplicates form one candidate. The escalate-everything candidate is `np.nextafter(max, inf)`, finite for JSON and still strictly above every score.
- Distinct candidates always have distinct escalation counts, so the "ties go to the higher t" rule is only exercised through the `_pick` helper (tested directly); it is kept as the explicit selection rule.
- The AUC is `None` when "phone >= server" has a single class; `main()` raises in that case rather than writing NaN into the JSON.
- `load_validation(engine)` reads only the `validation` split; the perturbed-test-rows test runs it against the ephemeral DB. `main()` not run (Task 11).

## Task 7 — evaluate.py
- `tune.py` exposes no "cascade accuracy at threshold" helper (it uses prefix sums over all candidates), so `evaluate` applies the rule directly (`score < threshold` escalates, via `np.where`). Both must keep the strict-less-than convention.
- `bootstrap_mean_difference` doubles as a CI-of-the-mean for a single policy (pass the accuracies as `diff`); the fixed seed means all four intervals use the same resamples, so they are paired.
- Printed report has no timestamp, only `chosen_on` from the config, so reruns diff clean.

## Task 8 — sample photos
- select_samples takes no accuracy by signature; main() slices read_records to image_id + phone score before use. When one side of the threshold is short it takes all of it and fills from the other side, printing that.
- samples.json holds boxes as [x1,y1,x2,y2]; JPEGs are copied with shutil.copyfile; stale *.jpg in app/assets/coco-samples are removed on re-run. SAMPLES_DIR added to config.py. main() not run (needs DB).

## Task 9 — Server detection service
- Server `detect.py` duplicates training's letterbox/gain/pad/NMS/scale_boxes steps (server must not import training); keep the two in sync if either changes. Stub tests use a (1,84,8400) tensor with a single anchor; a 1280x640 image checks the pad/gain un-mapping.
- mypy override for `ultralytics.*` plus `# type: ignore[attr-defined]` on `from ultralytics import YOLO`; `model.fuse(...)` result is cast via Any since ultralytics is untyped.
- `load_detection_model` is untested beyond the no-CUDA error (needs real weights + GPU); `DetectionConfig` ignores any `cascade` block in detection.json.
- Truncated JPEGs raise OSError at `.convert()`; mapped with UnidentifiedImageError and DecompressionBombError to ImageDecodeError.

## Task 10 — /detect endpoint

- Adding detection loading to the lifespan means every test that runs `create_app(load_resources=True)` must also monkeypatch `load_detection_model`/`load_detection_config` on `api.core.app` (see `_stub_loaders` in `server/tests/core/test_app.py`); otherwise they hit the CUDA check or missing weights.
- FastAPI's `app.routes` now yields `_IncludedRouter` entries without `.path`; assert on `app.openapi()["paths"]` instead.
- Detection warm-up runs one full 640 forward plus one `non_max_suppression` call and a CUDA synchronize, so neither cold start is billed to a request. The stub detector for tests returns a raw `(1, 84, 8400)` tensor with one anchor set, shared via `StubDetector` in `server/tests/conftest.py`.

## Task 12: records, threshold, test report, samples

- `predictions` over 2 x 4,952 images (YOLOv8x CUDA, YOLOv8n TFLite CPU) took about 5.5 minutes, not 10-30.
- `tune` prints no tolerance and `evaluate` prints no tolerance; the 0.01 tolerance and `chosen_on` are read from the `cascade` block in `detection.json`.
- The export parity figures are not reproduced by the four commands; they come from the export step's earlier output.
- The scoring metric is recall-only (fraction of GT boxes matched at IoU 0.5), so false positives are free.
- Tuner candidates exclude score 0 (no-detection images must escalate); evaluate and write_cascade reject threshold <= 0.
