# Learnings


## Task 1 — migration 0009
- Adding columns to `DetectionScan` breaks `test_detection_scan_migration.py` (it compares 0008 to the whole model, in order). Fixed by excluding the 0009 columns there (file outside the task's list, minimal edit). Future column-adding migrations need the same treatment, or that test should be made cumulative.
- The 0009 test mocks `op.add_column`/`op.drop_column` (no DB), same style as the 0008 test.

## Task 2 — scan-record contract
- `record_detection_scan` uses `record.model_dump()`, so new contract fields reach the model with no change to record.py; the field names must match the model columns exactly.

## Task 3 — calibration manifest
- `build_manifest` still opens each eligible file for width/height (via `build_entry`), so its tests write tiny PIL JPEGs into `tmp_path`; ground truth is synthetic, no COCO needed.
- Real run: 2014 eligible test images written to `training/data/coco/calibration-manifest.json` (gitignored).

## Task 4 — calibration endpoints
- Manifest cache is `functools.cache` on `load_manifest(path)`: exceptions are not cached, so creating the manifest after server start works without a restart. Cache is keyed by path, so env-var changes in tests pick up a different entry.
- The provider `get_calibration_manifest` reads `load_settings()` per request (env-driven); controller tests override it with a tmp-path manifest, and the "no manifest" test uses monkeypatched `CALIBRATION_MANIFEST` instead.
