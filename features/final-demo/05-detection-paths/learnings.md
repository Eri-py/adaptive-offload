# Learnings — Detection Paths

## Task 1 — Detection tables

- An unattached `sa.PrimaryKeyConstraint` has empty `.columns`; to compare a migration's PK with a model's, build a throwaway `sa.Table(name, MetaData(), *items)` from the mocked `op.create_table` args. Guard lives in `database/tests/common/test_detection_migration.py`.
- `JSONB` columns: model uses `sqlalchemy.dialects.postgresql.JSONB` and the migration `postgresql.JSONB()`; types match by class.
- `test_models.py` round-trip renamed `all_tables` and extended with both new tables (ScanRecord still not covered there).
