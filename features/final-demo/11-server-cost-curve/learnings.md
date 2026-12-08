# Learnings

- The `Interval` types differ: `coco.cascade.evaluate.Interval` is mean/ci_low/ci_high, `analysis.live.metrics.Interval` is low/high. `analysis.cost.curve` imports the first as `TestInterval`.
- Calibration unit tests use image scores 0.0 and 1.5 so the escalated split is the same whatever thresholds validation tunes to.
- Test frames in `tests/analysis/cost/test_curve.py` are built from seeded numpy data (`records`), and `test_report.py` reuses its `curve()` helper. `coco/cascade/fixtures.py` is the app reference fixture writer, not a records builder.
- `detection_predictions` has primary key (dataset, image_id, model_name), so the split is not part of the key: validation and test records in one test database need disjoint image ids (`tests/analysis/cost/test_run.py` offsets test ids by the image count).
- `analysis.cost.run.run` raises `MissingDataError` (empty validation or test) or `TooFewScansError` (from `filter_usable`) before anything is written; the config default is `coco.cascade.config.DETECTION_CONFIG_PATH`.
- Calibration scans in an integration test need `ping_ms` and `idle_ms` as well as the round trip, or `read_calibration_scans` drops them.
