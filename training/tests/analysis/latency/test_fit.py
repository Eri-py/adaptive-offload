"""Tests for the round-trip model fit."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from analysis.latency.fit import (
    MIN_SCANS,
    TooFewScansError,
    fit_scans,
    model_json,
    run,
    summary,
)
from analysis.latency.report import FIGURE_FILE, REPORT_FILE
from tests.analysis.live.test_records import _scan

START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
ASSET_KEYS = {
    "fitted_at",
    "intercept_ms",
    "ping_ms",
    "upload_kb",
    "idle_s",
    "fit_scans",
    "test_scans",
}


def _synthetic(count: int) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    ping = rng.uniform(20, 120, count)
    payload = rng.integers(50_000, 400_000, count)
    idle = rng.uniform(0, 20_000, count)
    measured = 40.0 + 1.5 * ping + 0.8 * payload / 1000.0 + 5.0 * idle / 1000.0
    return pd.DataFrame(
        {
            "recorded_at": [START + timedelta(minutes=i) for i in range(count)],
            "ping_ms": ping,
            "payload_bytes": payload,
            "idle_ms": idle,
            "server_round_trip_ms": measured,
        }
    )


def test_recovers_known_coefficients() -> None:
    result = fit_scans(_synthetic(50))
    assert result.intercept_ms == pytest.approx(40.0)
    assert result.ping_coef == pytest.approx(1.5)
    assert result.upload_kb_coef == pytest.approx(0.8)
    assert result.idle_s_coef == pytest.approx(5.0)
    assert result.model_error.median_abs_ms == pytest.approx(0.0, abs=1e-6)
    assert result.baseline_error.median_abs_ms > 1.0


def test_split_is_earliest_eighty_percent_floored() -> None:
    result = fit_scans(_synthetic(33))  # floor(26.4) = 26
    assert (result.fit_scans, result.test_scans) == (26, 7)
    assert result.fitted_at == (START + timedelta(minutes=25)).isoformat()
    assert result.last_scan_at == (START + timedelta(minutes=32)).isoformat()


def test_too_few_scans_raises() -> None:
    with pytest.raises(TooFewScansError) as error:
        fit_scans(_synthetic(MIN_SCANS - 1))
    assert error.value.count == MIN_SCANS - 1


def test_asset_parses_under_the_app_schema() -> None:
    payload = json.loads(model_json(fit_scans(_synthetic(40))))
    assert payload["version"] == 1
    assert set(payload["model"]) >= ASSET_KEYS
    for key in ASSET_KEYS - {"fitted_at"}:
        assert isinstance(payload["model"][key], int | float)
    assert isinstance(payload["model"]["fitted_at"], str)


def _insert(engine: Engine, count: int) -> None:
    frame = _synthetic(count)
    with Session(engine) as session:
        session.add_all(
            _scan(
                row.recorded_at.to_pydatetime(),
                photo_source="calibration",
                payload_bytes=int(row.payload_bytes),
                ping_ms=row.ping_ms,
                idle_ms=row.idle_ms,
                server_round_trip_ms=row.server_round_trip_ms,
            )
            for row in frame.itertuples()
        )
        session.commit()


def test_two_runs_write_identical_files(postgres_engine: Engine, tmp_path: Path) -> None:
    _insert(postgres_engine, 40)
    outputs = []
    for name in ("a", "b"):
        out = tmp_path / name
        run(postgres_engine, out / "model.json", out / "findings")
        outputs.append(
            [
                (out / "model.json").read_bytes(),
                (out / "findings" / REPORT_FILE).read_bytes(),
                (out / "findings" / FIGURE_FILE).read_bytes(),
            ]
        )
    assert outputs[0] == outputs[1]


def test_refusal_writes_nothing(postgres_engine: Engine, tmp_path: Path) -> None:
    _insert(postgres_engine, MIN_SCANS - 1)
    with pytest.raises(TooFewScansError):
        run(postgres_engine, tmp_path / "model.json", tmp_path / "findings")
    assert list(tmp_path.iterdir()) == []


def test_predictions_are_floored_at_the_ping() -> None:
    frame = _synthetic(40)
    frame["server_round_trip_ms"] = 0.5 * frame["ping_ms"]  # unclamped fit lands below ping
    result = fit_scans(frame)
    test_ping = frame["ping_ms"].iloc[result.fit_scans :].tolist()
    assert result.model_predicted == pytest.approx(test_ping)
    assert result.model_error.mean_signed_ms == pytest.approx(
        np.mean(np.array(test_ping) - np.array(result.measured))
    )


def test_summary_lists_counts_errors_and_paths(tmp_path: Path) -> None:
    result = fit_scans(_synthetic(40))
    text = summary(result, tmp_path / "model.json", tmp_path / "findings")
    assert "Scans: 32 fit, 8 test" in text
    for stats in (result.model_error, result.baseline_error):
        assert f"median abs {stats.median_abs_ms:.1f} ms" in text
        assert f"p90 abs {stats.p90_abs_ms:.1f} ms" in text
        assert f"mean signed {stats.mean_signed_ms:+.1f} ms" in text
    assert str(tmp_path / "model.json") in text
    assert str(tmp_path / "findings" / REPORT_FILE) in text
    assert str(tmp_path / "findings" / FIGURE_FILE) in text
