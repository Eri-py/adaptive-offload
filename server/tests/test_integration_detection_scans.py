"""End-to-end detection-scan tests: a posted record lands in Postgres with its fields intact.

The real writer is bound to the ephemeral Postgres engine via a dependency override (the shared
`app` fixture stubs it), so production still resolves `DATABASE_URL` lazily.
"""

from functools import partial
from typing import Any

import pytest
from common.models import DetectionScan
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from api.dependencies.providers import get_detection_scan_recorder
from api.services.detection_scans.record import record_detection_scan

_SERVER_FIELDS = {
    "server_round_trip_ms": 310.0,
    "server_compute_ms": 140.0,
    "server_request_id": "detect-abc",
    "server_detections": 4,
    "server_image_score": 0.62,
}


def _payload(**overrides: Any) -> dict[str, Any]:
    """A valid phone-confident camera record; each test overrides what defines its scenario."""
    base: dict[str, Any] = {
        "photo_source": "camera",
        "sample_image_id": None,
        "image_width": 640,
        "image_height": 480,
        "payload_bytes": 61234,
        "image_score": 0.18,
        "threshold": 0.35,
        "budget_ms": 800.0,
        "phone_ms": 210.0,
        "remaining_budget_ms": 590.0,
        "predicted_round_trip_ms": 320.0,
        "estimate_age_ms": 1200.0,
        "ping_ms": None,
        "idle_ms": None,
        "estimator": None,
        "estimator_model_id": None,
        "estimate_samples": 6,
        "estimate_offload_samples": 2,
        "estimate_probe_samples": 4,
        "probe_allowance_ms": 127.0,
        "path": "phone",
        "reason": "confident",
        "escalation_failed": False,
        "failure_kind": None,
        "failure_message": None,
        "phone_prepare_ms": 35.0,
        "phone_decode_ms": 28.0,
        "phone_model_ms": 160.0,
        "phone_postprocess_ms": 22.0,
        "server_round_trip_ms": None,
        "server_compute_ms": None,
        "server_request_id": None,
        "total_wait_ms": 215.0,
        "budget_met": True,
        "phone_detections": 3,
        "phone_found": None,
        "server_detections": None,
        "server_image_score": None,
        "server_found": None,
        "known_objects": None,
        "other_path_recorded": False,
        "other_path_failure": None,
    }
    return {**base, **overrides}


def _post(app: FastAPI, engine: Engine, payload: dict[str, Any]) -> str:
    app.dependency_overrides[get_detection_scan_recorder] = lambda: partial(
        record_detection_scan, engine=engine
    )
    with TestClient(app) as client:
        response = client.post("/detection-scans", json=payload)
    assert response.status_code == 200
    scan_id: str = response.json()["id"]
    return scan_id


def _rows(engine: Engine) -> list[DetectionScan]:
    # Fresh session: instances are detached after commit, so read back rather than reuse them.
    with Session(engine) as session:
        return list(session.scalars(select(DetectionScan)))


def _assert_round_trip(row: DetectionScan, payload: dict[str, Any]) -> None:
    for field, value in payload.items():
        stored = getattr(row, field)
        assert stored == (pytest.approx(value) if isinstance(value, float) else value), field


def test_escalated_sample_scan(app: FastAPI, postgres_engine: Engine) -> None:
    payload = _payload(
        photo_source="sample",
        sample_image_id=4821,
        image_score=0.52,
        remaining_budget_ms=640.0,
        phone_ms=160.0,
        path="server",
        reason="fits",
        total_wait_ms=480.0,
        phone_detections=2,
        phone_found=1,
        server_found=3,
        known_objects=3,
        **_SERVER_FIELDS,
    )

    scan_id = _post(app, postgres_engine, payload)

    rows = _rows(postgres_engine)
    assert len(rows) == 1
    assert rows[0].id == scan_id
    assert rows[0].recorded_at.tzinfo is not None
    _assert_round_trip(rows[0], payload)


def test_calibration_scan_with_estimate_inputs(app: FastAPI, postgres_engine: Engine) -> None:
    payload = _payload(
        photo_source="calibration",
        ping_ms=42.5,
        idle_ms=1500.0,
        estimator="model",
        estimator_model_id="m-1",
        path="server",
        reason="fits",
        **_SERVER_FIELDS,
    )

    _post(app, postgres_engine, payload)

    _assert_round_trip(_rows(postgres_engine)[0], payload)


def test_phone_kept_over_budget_camera_scan(app: FastAPI, postgres_engine: Engine) -> None:
    payload = _payload(
        image_score=0.58,
        remaining_budget_ms=150.0,
        predicted_round_trip_ms=420.0,
        path="phone_kept",
        reason="over_budget",
    )

    scan_id = _post(app, postgres_engine, payload)

    rows = _rows(postgres_engine)
    assert len(rows) == 1
    assert rows[0].id == scan_id
    assert rows[0].server_round_trip_ms is None
    assert rows[0].server_request_id is None
    assert rows[0].sample_image_id is None
    _assert_round_trip(rows[0], payload)


def test_phone_scan_with_other_path_recorded(app: FastAPI, postgres_engine: Engine) -> None:
    payload = _payload(
        photo_source="sample",
        sample_image_id=977,
        other_path_recorded=True,
        phone_found=2,
        server_found=3,
        known_objects=3,
        **_SERVER_FIELDS,
    )

    scan_id = _post(app, postgres_engine, payload)

    rows = _rows(postgres_engine)
    assert len(rows) == 1
    assert rows[0].id == scan_id
    assert rows[0].path == "phone" and rows[0].other_path_recorded
    _assert_round_trip(rows[0], payload)
