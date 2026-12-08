"""Integration test for `analysis.replay.run` against Postgres."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from analysis.latency.fit import TooFewScansError
from analysis.replay.report import FIGURE_FILE, REPORT_FILE
from analysis.replay.run import run
from tests.analysis.live.test_records import _scan

RESAMPLES = 20
USABLE = 34
START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def _calibration(index: int, **fields: object) -> object:
    values: dict[str, object] = {
        "photo_source": "calibration",
        "server_round_trip_ms": 250.0 + index,
        "ping_ms": 40.0,
        "idle_ms": 1000.0,
        "predicted_round_trip_ms": 200.0,
        "image_score": 0.2 + 0.02 * (index % 30),
        "phone_found": 1,
        "server_found": 3,
        "known_objects": 4,
    }
    values.update(fields)
    return _scan(START + timedelta(minutes=index), **values)


def _insert(engine: Engine, usable: int) -> None:
    rows = [_calibration(i) for i in range(usable)]
    rows += [
        _calibration(usable, known_objects=0),
        _calibration(usable + 1, server_found=None),
        _calibration(usable + 2, phone_found=None),
        _calibration(usable + 3, server_round_trip_ms=None),
        _scan(START + timedelta(hours=1), photo_source="camera", server_round_trip_ms=300.0),
    ]
    with Session(engine) as session:
        session.add_all(rows)
        session.commit()


def _model(tmp_path: Path) -> Path:
    path = tmp_path / "model.json"
    fitted = {"intercept_ms": 90.0, "ping_ms": 1.0, "upload_kb": 2.0, "idle_s": 10.0}
    path.write_text(json.dumps({"version": 1, "model": fitted}))
    return path


def test_run_writes_findings_and_is_reproducible(postgres_engine: Engine, tmp_path: Path) -> None:
    _insert(postgres_engine, USABLE)
    model = _model(tmp_path)
    first_dir, second_dir = tmp_path / "first", tmp_path / "second"

    results = run(postgres_engine, model, first_dir, RESAMPLES)
    run(postgres_engine, model, second_dir, RESAMPLES)

    assert results.used == USABLE
    assert results.left_out == 4
    report = (first_dir / REPORT_FILE).read_text()
    assert "- Left out: 4" in report
    assert "2026-12-01T10:00:00+00:00 to 2026-12-01T10:33:00+00:00" in report
    for name in (REPORT_FILE, FIGURE_FILE):
        assert (first_dir / name).read_bytes() == (second_dir / name).read_bytes()


def test_too_few_usable_scans_writes_nothing(postgres_engine: Engine, tmp_path: Path) -> None:
    _insert(postgres_engine, 10)
    findings = tmp_path / "findings"

    with pytest.raises(TooFewScansError) as caught:
        run(postgres_engine, _model(tmp_path), findings, RESAMPLES)

    assert caught.value.count == 10
    assert not findings.exists()
