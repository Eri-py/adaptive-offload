from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.contracts.scans import ScanRecordRequest
from api.dependencies.providers import get_scan_recorder

_BODY: dict[str, Any] = {
    "estimate_samples": 4,
    "estimate_offload_samples": 1,
    "estimate_probe_samples": 3,
    "probe_allowance_ms": 127.0,
    "payload_bytes": 2048,
    "chosen_path": "local",
    "offload_attempted": False,
    "offload_failed": False,
    "fell_back_to_local": False,
    "total_waited_ms": 120.0,
    "budget_met": True,
    "other_path_recorded": False,
    "photo_source": "camera",
}


def test_valid_body_returns_id(client: TestClient) -> None:
    response = client.post("/scans", json=_BODY)

    assert response.status_code == 200
    assert response.json() == {"id": "stub-scan-id"}


def test_recorder_receives_parsed_record(app: FastAPI) -> None:
    seen: list[ScanRecordRequest] = []

    def recorder(record: ScanRecordRequest) -> str:
        seen.append(record)
        return "abc"

    app.dependency_overrides[get_scan_recorder] = lambda: recorder
    with TestClient(app) as client:
        client.post("/scans", json={**_BODY, "budget_ms": 250.0})

    assert seen[0].budget_ms == 250.0
    assert seen[0].predicted_offload_ms is None


@pytest.mark.parametrize("missing", ["chosen_path", "total_waited_ms", "photo_source"])
def test_missing_required_field_is_422(client: TestClient, missing: str) -> None:
    body = {key: value for key, value in _BODY.items() if key != missing}

    assert client.post("/scans", json=body).status_code == 422


@pytest.mark.parametrize(
    ("field", "value"), [("chosen_path", "offlaod"), ("photo_source", "gallery")]
)
def test_unknown_enum_value_is_422(client: TestClient, field: str, value: str) -> None:
    assert client.post("/scans", json={**_BODY, field: value}).status_code == 422


def test_insert_failure_is_not_200(app: FastAPI) -> None:
    def failing(record: ScanRecordRequest) -> str:
        raise RuntimeError("database down")

    app.dependency_overrides[get_scan_recorder] = lambda: failing
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/scans", json=_BODY)

    assert response.status_code == 500
