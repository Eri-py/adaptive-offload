"""Tests for `analysis.latency.records.read_calibration_scans`."""

from datetime import UTC, datetime

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from analysis.latency.records import read_calibration_scans
from tests.analysis.live.test_records import _scan


def _at(minute: int) -> datetime:
    return datetime(2026, 12, 1, 10, minute, tzinfo=UTC)


def test_only_complete_calibration_rows_in_order(postgres_engine: Engine) -> None:
    full = {"server_round_trip_ms": 300.0, "ping_ms": 40.0, "idle_ms": 1000.0}
    with Session(postgres_engine) as session:
        session.add_all(
            [
                _scan(_at(3), photo_source="calibration", **full),
                _scan(_at(1), photo_source="calibration", **full),
                _scan(_at(2), photo_source="camera", **full),
                _scan(_at(4), photo_source="calibration", **{**full, "ping_ms": None}),
                _scan(_at(5), photo_source="calibration", **{**full, "idle_ms": None}),
                _scan(_at(6), photo_source="calibration", **{**full, "server_round_trip_ms": None}),
            ]
        )
        session.commit()
    frame = read_calibration_scans(postgres_engine)
    assert [t.minute for t in frame["recorded_at"]] == [1, 3]
