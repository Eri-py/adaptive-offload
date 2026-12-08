# Learnings

- The `Interval` types differ: `coco.cascade.evaluate.Interval` is mean/ci_low/ci_high, `analysis.live.metrics.Interval` is low/high. `analysis.cost.curve` imports the first as `TestInterval`.
- Calibration unit tests use image scores 0.0 and 1.5 so the escalated split is the same whatever thresholds validation tunes to.
- Test frames in `tests/analysis/cost/test_curve.py` are built from seeded numpy data (`records`), and `test_report.py` reuses its `curve()` helper. `coco/cascade/fixtures.py` is the app reference fixture writer, not a records builder.
