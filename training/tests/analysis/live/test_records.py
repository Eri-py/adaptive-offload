"""Tests for `analysis.live.records.read_scans`."""

from datetime import UTC, datetime

from common.models import DetectionScan
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from analysis.live.records import read_scans


def _scan(recorded_at: datetime, **fields: object) -> DetectionScan:
    values: dict[str, object] = {
        "recorded_at": recorded_at,
        "photo_source": "sample",
        "image_width": 640,
        "image_height": 480,
        "payload_bytes": 1234,
        "image_score": 0.9,
        "threshold": 0.8,
        "phone_ms": 30.0,
        "estimate_samples": 0,
        "estimate_offload_samples": 0,
        "estimate_probe_samples": 0,
        "probe_allowance_ms": 0.0,
        "path": "phone",
        "reason": "confident",
        "escalation_failed": False,
        "phone_prepare_ms": 8.0,
        "phone_decode_ms": 10.0,
        "phone_model_ms": 15.0,
        "phone_postprocess_ms": 5.0,
        "total_wait_ms": 40.0,
        "budget_met": True,
        "phone_detections": 2,
        "other_path_recorded": False,
    }
    values.update(fields)
    return DetectionScan(**values)


def test_read_scans_returns_every_row_with_typed_columns(postgres_engine: Engine) -> None:
    first = datetime(2026, 12, 7, 19, 0, tzinfo=UTC)
    second = datetime(2026, 12, 7, 19, 5, tzinfo=UTC)
    with Session(postgres_engine) as session:
        session.add_all(
            [
                _scan(first, phone_found=3, known_objects=5),
                _scan(second, path="server", reason="fits", budget_ms=400.0),
            ]
        )
        session.commit()

    df = read_scans(postgres_engine).sort_values("recorded_at").reset_index(drop=True)

    assert len(df) == 2
    assert len(df.columns) == len(DetectionScan.__table__.columns)
    assert df["recorded_at"].dt.tz is not None
    assert df["recorded_at"].iloc[0] == first
    assert list(df["path"]) == ["phone", "server"]
    assert list(df["reason"]) == ["confident", "fits"]
    assert df["budget_met"].dtype == bool
    assert df["payload_bytes"].iloc[0] == 1234
    assert df["phone_ms"].iloc[0] == 30.0
    assert df["budget_ms"].isna().iloc[0]
    assert df["budget_ms"].iloc[1] == 400.0
    assert df["phone_found"].iloc[0] == 3
    assert df["phone_found"].isna().iloc[1]


def test_read_scans_of_an_empty_table_has_every_column(postgres_engine: Engine) -> None:
    df = read_scans(postgres_engine)

    assert df.empty
    assert "recorded_at" in df.columns


def test_read_scans_orders_by_recorded_at_then_id(postgres_engine: Engine) -> None:
    late = datetime(2026, 12, 7, 20, tzinfo=UTC)
    early = datetime(2026, 12, 7, 19, tzinfo=UTC)
    with Session(postgres_engine) as session:
        session.add_all([_scan(late), _scan(early), _scan(early)])
        session.commit()

    frame = read_scans(postgres_engine)

    assert list(frame["recorded_at"]) == [early, early, late]
    assert list(frame["id"][:2]) == sorted(frame["id"][:2])
