import logging

import pytest
from common.models import DetectRequest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from api.services.detection import request_log
from api.services.detection.detect import Detection, DetectionResult
from api.services.detection.request_log import log_detect_request

_RESULT = DetectionResult(
    detections=[Detection(2, "class2", 0.9, (1.0, 2.0, 3.0, 4.0))],
    image_score=0.9,
    compute_ms=12.5,
    model_name="yolov8x",
    gflops=258.5,
    image_width=640,
    image_height=480,
)


def test_writes_one_row_and_returns_its_id(postgres_engine: Engine) -> None:
    request_id = log_detect_request(
        _RESULT, payload_bytes=2048, total_ms=30.25, engine=postgres_engine
    )

    with Session(postgres_engine) as session:
        rows = session.scalars(select(DetectRequest)).all()
    assert len(rows) == 1
    row = rows[0]
    assert request_id is not None
    assert row.id == request_id
    assert row.payload_bytes == 2048
    assert (row.image_width, row.image_height) == (640, 480)
    assert row.num_detections == 1
    assert row.image_score == 0.9
    assert row.compute_ms == 12.5
    assert row.total_ms == 30.25
    assert row.requested_at is not None


def test_missing_table_is_swallowed_and_warns(
    postgres_engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    DetectRequest.__table__.drop(postgres_engine)  # type: ignore[attr-defined]
    with caplog.at_level(logging.WARNING, logger=request_log.__name__):
        request_id = log_detect_request(
            _RESULT, payload_bytes=1, total_ms=1.0, engine=postgres_engine
        )

    assert request_id is None
    assert any(record.levelno == logging.WARNING for record in caplog.records)


def test_unset_database_url_is_swallowed_and_warns(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(request_log, "_engine", None)

    with caplog.at_level(logging.WARNING, logger=request_log.__name__):
        assert log_detect_request(_RESULT, payload_bytes=1, total_ms=1.0) is None

    assert any("DATABASE_URL" in record.getMessage() for record in caplog.records)
