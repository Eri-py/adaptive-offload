"""Guard that migration 0008 declares the columns `DetectionScan` had when it was written.

Columns added by later migrations (0009: see `test_estimate_inputs_migration.py`) are
excluded from the comparison.

Nothing executes migrations in the test suite, so this compares the arguments
the migration passes to `op.create_table` against the model's `__table__`.
"""

import importlib.util
from pathlib import Path
from typing import Any
from unittest.mock import patch

import sqlalchemy as sa

from common.models import DetectionScan

_ADDED_LATER = {"ping_ms", "idle_ms", "estimator", "estimator_model_id"}

_MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "versions"
    / "0008_create_detection_scans_table.py"
)


def _created_tables() -> dict[str, list[Any]]:
    spec = importlib.util.spec_from_file_location("migration_0008", _MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    created: dict[str, list[Any]] = {}
    with patch.object(
        module.op, "create_table", side_effect=lambda name, *items: created.update({name: items})
    ):
        module.upgrade()
    return created


def test_migration_columns_match_model() -> None:
    table: sa.Table = DetectionScan.__table__  # type: ignore[assignment]
    items = _created_tables()[table.name]
    migrated_table = sa.Table(table.name, sa.MetaData(), *items)

    modeled_columns = [c for c in table.columns if c.name not in _ADDED_LATER]
    assert [c.name for c in migrated_table.columns] == [c.name for c in modeled_columns]
    for migrated, modeled in zip(migrated_table.columns, modeled_columns, strict=True):
        assert type(migrated.type) is type(modeled.type), migrated.name
        assert migrated.nullable == modeled.nullable, migrated.name
    assert [c.name for c in migrated_table.primary_key.columns] == [
        c.name for c in table.primary_key.columns
    ]
