"""Guard that migration 0009 adds exactly the estimate-input columns `DetectionScan` has.

Nothing executes migrations in the test suite, so this compares the arguments
the migration passes to `op.add_column` / `op.drop_column` against the model.
"""

import importlib.util
from pathlib import Path
from typing import Any
from unittest.mock import patch

import sqlalchemy as sa

from common.models import DetectionScan

_MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "versions"
    / "0009_add_estimate_inputs_to_detection_scans.py"
)
_ADDED = ["ping_ms", "idle_ms", "estimator", "estimator_model_id"]


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("migration_0009", _MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_upgrade_adds_nullable_columns_matching_model() -> None:
    module = _load()
    added: list[tuple[str, sa.Column[Any]]] = []
    with patch.object(
        module.op, "add_column", side_effect=lambda table, column: added.append((table, column))
    ):
        module.upgrade()

    table: sa.Table = DetectionScan.__table__  # type: ignore[assignment]
    assert [name for _, name in ((t, c.name) for t, c in added)] == _ADDED
    for table_name, column in added:
        modeled = table.columns[column.name]
        assert table_name == table.name
        assert column.nullable is True
        assert type(column.type) is type(modeled.type), column.name
        assert modeled.nullable is True, column.name


def test_downgrade_drops_every_added_column() -> None:
    module = _load()
    dropped: list[tuple[str, str]] = []
    with patch.object(
        module.op, "drop_column", side_effect=lambda table, name: dropped.append((table, name))
    ):
        module.downgrade()

    assert {name for _, name in dropped} == set(_ADDED)
    assert {table for table, _ in dropped} == {DetectionScan.__tablename__}


def test_revision_chain() -> None:
    module = _load()
    assert (module.revision, module.down_revision) == ("0009", "0008")
