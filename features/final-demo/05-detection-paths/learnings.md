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
