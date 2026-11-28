import pytest
from common.models import ScanRecord
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from api.contracts.scans import ScanRecordRequest
from api.services.scans.record import record_scan

_REQUEST = ScanRecordRequest(
    budget_ms=500.0,
    estimate_samples=4,
    estimate_offload_samples=1,
    estimate_probe_samples=3,
    probe_allowance_ms=127.0,
    payload_bytes=2048,
    chosen_path="offload",
    offload_attempted=True,
    offload_failed=False,
    fell_back_to_local=False,
    total_waited_ms=312.5,
    budget_met=True,
    other_path_recorded=False,
    photo_source="library",
)


def test_writes_one_row_and_returns_its_id(postgres_engine: Engine) -> None:
    record_id = record_scan(_REQUEST, engine=postgres_engine)

    with Session(postgres_engine) as session:
        rows = session.scalars(select(ScanRecord)).all()
    assert len(rows) == 1
    row = rows[0]
    assert row.id == record_id
    assert row.recorded_at.tzinfo is not None
    assert row.budget_ms == 500.0
    assert row.predicted_offload_ms is None
    assert row.chosen_path == "offload"
    assert row.total_waited_ms == 312.5
    assert row.budget_met is True


def test_failure_propagates(postgres_engine: Engine) -> None:
    # The ephemeral DB has every table, so drop it; unlike the request log, the error must surface.
    with postgres_engine.begin() as connection:
        connection.execute(text("DROP TABLE scan_records"))

    with pytest.raises(ProgrammingError):
        record_scan(_REQUEST, engine=postgres_engine)
