# Learnings


## Task 1 — migration 0009
- Adding columns to `DetectionScan` breaks `test_detection_scan_migration.py` (it compares 0008 to the whole model, in order). Fixed by excluding the 0009 columns there (file outside the task's list, minimal edit). Future column-adding migrations need the same treatment, or that test should be made cumulative.
- The 0009 test mocks `op.add_column`/`op.drop_column` (no DB), same style as the 0008 test.
