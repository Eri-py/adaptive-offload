"""Guard that migration 0007 declares exactly the columns the detection models do.

Nothing executes migrations in the test suite, so this compares the arguments
the migration passes to `op.create_table` against each model's `__table__`.
"""

import importlib.util
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
import sqlalchemy as sa

from common.models import DetectionPrediction, DetectRequest

_MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "versions"
    / "0007_create_detection_tables.py"
)


def _created_tables() -> dict[str, list[Any]]:
    spec = importlib.util.spec_from_file_location("migration_0007", _MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    created: dict[str, list[Any]] = {}
    with patch.object(
        module.op, "create_table", side_effect=lambda name, *items: created.update({name: items})
    ):
        module.upgrade()
    return created


@pytest.mark.parametrize("model", [DetectionPrediction, DetectRequest])
def test_migration_columns_match_model(model: type[DetectionPrediction | DetectRequest]) -> None:
    table: sa.Table = model.__table__  # type: ignore[assignment]
    items = _created_tables()[table.name]
    migrated_table = sa.Table(table.name, sa.MetaData(), *items)

    assert [c.name for c in migrated_table.columns] == [c.name for c in table.columns]
    for migrated, modeled in zip(migrated_table.columns, table.columns, strict=True):
        assert type(migrated.type) is type(modeled.type), migrated.name
        assert migrated.nullable == modeled.nullable, migrated.name
    assert [c.name for c in migrated_table.primary_key.columns] == [
        c.name for c in table.primary_key.columns
    ]
