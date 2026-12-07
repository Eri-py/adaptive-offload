from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.contracts.detection_scans import DetectionScanRequest
from api.dependencies.providers import get_detection_scan_recorder

_BODY: dict[str, Any] = {
    "photo_source": "camera",
    "image_width": 640,
    "image_height": 480,
    "payload_bytes": 51200,
    "image_score": 0.31,
    "threshold": 0.42,
    "phone_ms": 180.0,
    "estimate_samples": 4,
    "estimate_offload_samples": 1,
    "estimate_probe_samples": 3,
    "probe_allowance_ms": 127.0,
    "path": "phone",
    "reason": "confident",
    "escalation_failed": False,
    "phone_prepare_ms": 5.0,
    "phone_decode_ms": 12.0,
    "phone_model_ms": 150.0,
    "phone_postprocess_ms": 18.0,
    "total_wait_ms": 185.0,
    "budget_met": True,
    "phone_detections": 3,
    "other_path_recorded": False,
}


def test_valid_body_returns_id(client: TestClient) -> None:
    response = client.post("/detection-scans", json=_BODY)

    assert response.status_code == 200
    assert response.json() == {"id": "stub-detection-scan-id"}


def test_recorder_receives_parsed_record(app: FastAPI) -> None:
    seen: list[DetectionScanRequest] = []

    def recorder(record: DetectionScanRequest) -> str:
        seen.append(record)
        return "abc"

    app.dependency_overrides[get_detection_scan_recorder] = lambda: recorder
    with TestClient(app) as client:
        client.post("/detection-scans", json={**_BODY, "budget_ms": 250.0})

    assert seen[0].budget_ms == 250.0
    assert seen[0].server_round_trip_ms is None


def test_calibration_record_with_estimate_inputs_is_parsed(app: FastAPI) -> None:
    seen: list[DetectionScanRequest] = []

    def recorder(record: DetectionScanRequest) -> str:
        seen.append(record)
        return "abc"

    body = {
        **_BODY,
        "photo_source": "calibration",
        "ping_ms": 42.5,
        "idle_ms": 1500.0,
        "estimator": "model",
        "estimator_model_id": "m-1",
    }
    app.dependency_overrides[get_detection_scan_recorder] = lambda: recorder
    with TestClient(app) as client:
        assert client.post("/detection-scans", json=body).status_code == 200

    assert seen[0].photo_source == "calibration"
    assert (seen[0].ping_ms, seen[0].idle_ms) == (42.5, 1500.0)
    assert (seen[0].estimator, seen[0].estimator_model_id) == ("model", "m-1")


def test_unknown_estimator_is_422(client: TestClient) -> None:
    assert client.post("/detection-scans", json={**_BODY, "estimator": "magic"}).status_code == 422


@pytest.mark.parametrize("missing", ["path", "image_score", "photo_source", "budget_met"])
def test_missing_required_field_is_422(client: TestClient, missing: str) -> None:
    body = {key: value for key, value in _BODY.items() if key != missing}

    assert client.post("/detection-scans", json=body).status_code == 422


@pytest.mark.parametrize(
    ("field", "value"),
    [("path", "cloud"), ("reason", "because"), ("photo_source", "gallery")],
)
def test_unknown_enum_value_is_422(client: TestClient, field: str, value: str) -> None:
    assert client.post("/detection-scans", json={**_BODY, field: value}).status_code == 422


def test_insert_failure_is_not_200(app: FastAPI) -> None:
    def failing(record: DetectionScanRequest) -> str:
        raise RuntimeError("database down")

    app.dependency_overrides[get_detection_scan_recorder] = lambda: failing
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/detection-scans", json=_BODY)

    assert response.status_code == 500
