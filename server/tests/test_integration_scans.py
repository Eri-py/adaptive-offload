"""End-to-end scan-record tests: a posted record lands in Postgres with its fields intact.

The real writer is bound to the ephemeral Postgres engine via a dependency override (the shared
`app` fixture stubs it), so production still resolves `DATABASE_URL` lazily.
"""

from functools import partial
from typing import Any

import pytest
from common.models import ScanRecord
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from api.dependencies.providers import get_scan_recorder
from api.services.scans.record import record_scan


def _payload(**overrides: Any) -> dict[str, Any]:
    """A valid local-path record; each test overrides the fields that define its scenario."""
    base: dict[str, Any] = {
        "budget_ms": 800.0,
        "predicted_offload_ms": 420.5,
        "estimate_age_ms": 1500.0,
        "estimate_samples": 6,
        "estimate_offload_samples": 2,
        "estimate_probe_samples": 4,
        "probe_allowance_ms": 127.0,
        "payload_bytes": 48213,
        "chosen_path": "local",
        "offload_attempted": False,
        "offload_failed": False,
        "fell_back_to_local": False,
        "failure_reason": None,
        "total_waited_ms": 130.0,
        "budget_met": True,
        "chosen_predicted_label": 12,
        "chosen_predicted_name": "Species 12",
        "chosen_max_probability": 0.81,
        "chosen_top2_margin": 0.4,
        "chosen_latency_ms": 120.0,
        "chosen_model_ms": 95.0,
        "chosen_correct": True,
        "other_path_recorded": False,
        "photo_source": "library",
        "photo_file": "bird.jpg",
        "true_label": 12,
        "true_species": "Species 12",
    }
    return {**base, **overrides}


def _post(app: FastAPI, engine: Engine, payload: dict[str, Any]) -> str:
    app.dependency_overrides[get_scan_recorder] = lambda: partial(record_scan, engine=engine)
    with TestClient(app) as client:
        response = client.post("/scans", json=payload)
    assert response.status_code == 200
    scan_id: str = response.json()["id"]
    return scan_id


def _rows(engine: Engine) -> list[ScanRecord]:
    # Fresh session: instances are detached after commit, so read back rather than reuse them.
    with Session(engine) as session:
        return list(session.scalars(select(ScanRecord)))


def _assert_round_trip(row: ScanRecord, payload: dict[str, Any]) -> None:
    for field, value in payload.items():
        stored = getattr(row, field)
        assert stored == (pytest.approx(value) if isinstance(value, float) else value), field


def test_offload_record_with_classify_request_id(app: FastAPI, postgres_engine: Engine) -> None:
    payload = _payload(
        chosen_path="offload",
        offload_attempted=True,
        chosen_latency_ms=380.0,
        total_waited_ms=385.0,
        classify_request_id="classify-abc",
        other_path_recorded=True,
        other_predicted_label=12,
        other_predicted_name="Species 12",
        other_max_probability=0.7,
        other_top2_margin=0.3,
        other_latency_ms=118.0,
        other_correct=True,
    )

    scan_id = _post(app, postgres_engine, payload)

    rows = _rows(postgres_engine)
    assert len(rows) == 1
    assert rows[0].id == scan_id
    assert rows[0].recorded_at.tzinfo is not None
    _assert_round_trip(rows[0], payload)


def test_local_record_without_offload_estimate(app: FastAPI, postgres_engine: Engine) -> None:
    payload = _payload(
        predicted_offload_ms=None,
        estimate_age_ms=None,
        estimate_samples=0,
        estimate_offload_samples=0,
        estimate_probe_samples=0,
    )

    scan_id = _post(app, postgres_engine, payload)

    rows = _rows(postgres_engine)
    assert len(rows) == 1
    assert rows[0].id == scan_id
    assert rows[0].predicted_offload_ms is None
    assert rows[0].estimate_age_ms is None
    assert rows[0].classify_request_id is None
    _assert_round_trip(rows[0], payload)


def test_fallback_record_waited_longer_than_chosen_latency(
    app: FastAPI, postgres_engine: Engine
) -> None:
    payload = _payload(
        offload_attempted=True,
        offload_failed=True,
        fell_back_to_local=True,
        failure_reason="timeout",
        chosen_latency_ms=120.0,
        total_waited_ms=2120.0,
        budget_met=False,
    )

    scan_id = _post(app, postgres_engine, payload)

    rows = _rows(postgres_engine)
    assert len(rows) == 1
    assert rows[0].id == scan_id
    assert rows[0].offload_failed and rows[0].fell_back_to_local
    assert rows[0].chosen_latency_ms is not None
    assert rows[0].total_waited_ms > rows[0].chosen_latency_ms
    _assert_round_trip(rows[0], payload)
