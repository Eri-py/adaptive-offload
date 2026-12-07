import pytest
from common.models import DetectionScan
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from api.contracts.detection_scans import DetectionScanRequest
from api.services.detection_scans.record import record_detection_scan

_REQUEST = DetectionScanRequest(
    photo_source="sample",
    sample_image_id=42,
    image_width=640,
    image_height=480,
    payload_bytes=51200,
    image_score=0.61,
    threshold=0.42,
    budget_ms=500.0,
    phone_ms=180.0,
    estimate_samples=4,
    estimate_offload_samples=1,
    estimate_probe_samples=3,
    probe_allowance_ms=127.0,
    path="server",
    reason="fits",
    escalation_failed=False,
    phone_prepare_ms=5.0,
    phone_decode_ms=12.0,
    phone_model_ms=150.0,
    phone_postprocess_ms=18.0,
    server_round_trip_ms=210.0,
    total_wait_ms=390.0,
    budget_met=True,
    phone_detections=3,
    other_path_recorded=False,
)


def test_writes_one_row_and_returns_its_id(postgres_engine: Engine) -> None:
    record_id = record_detection_scan(_REQUEST, engine=postgres_engine)

    with Session(postgres_engine) as session:
        rows = session.scalars(select(DetectionScan)).all()
    assert len(rows) == 1
    row = rows[0]
    assert row.id == record_id
    assert row.recorded_at.tzinfo is not None
    assert row.sample_image_id == 42
    assert row.budget_ms == 500.0
    assert row.remaining_budget_ms is None
    assert row.path == "server"
    assert row.server_round_trip_ms == 210.0
    assert row.budget_met is True


def test_failure_propagates(postgres_engine: Engine) -> None:
    with postgres_engine.begin() as connection:
        connection.execute(text("DROP TABLE detection_scans"))

    with pytest.raises(ProgrammingError):
        record_detection_scan(_REQUEST, engine=postgres_engine)
