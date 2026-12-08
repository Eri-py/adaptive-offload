"""Integration test for `analysis.cost.run` against Postgres."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from analysis.cost.report import FIGURE_FILE, REPORT_FILE
from analysis.cost.run import MissingDataError, run
from analysis.latency.fit import TooFewScansError
from coco.cascade import config
from coco.cascade.store import ImageRecord, write_records
from tests.analysis.live.test_records import _scan

RESAMPLES = 20
USABLE = 34
IMAGES = 200
START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def _write_split(engine: Engine, split: str, seed: int, first_id: int) -> None:
    # The table's key ignores the split, so each split needs its own image ids.
    rng = np.random.default_rng(seed)
    score = rng.uniform(0.05, 1.0, IMAGES)
    phone_accuracy = np.clip(score + rng.normal(0, 0.2, IMAGES), 0, 1)
    server_accuracy = np.clip(0.9 + rng.normal(0, 0.1, IMAGES), 0, 1)
    for model, scores, accuracy in (
        (config.PHONE_MODEL_NAME, score, phone_accuracy),
        (config.SERVER_MODEL_NAME, np.ones(IMAGES), server_accuracy),
    ):
        records = [
            ImageRecord(first_id + i, [], float(scores[i]), float(accuracy[i]), 1, 1.0)
            for i in range(IMAGES)
        ]
        write_records(engine, config.DATASET_NAME, split, model, records)


def _insert_scans(engine: Engine, unmeasured: int = 0) -> None:
    rows = [
        _scan(
            START + timedelta(minutes=i),
            photo_source="calibration",
            server_round_trip_ms=250.0 + i,
            ping_ms=40.0,
            idle_ms=1000.0,
            image_score=0.2 + 0.02 * (i % 30),
            phone_found=1,
            server_found=3,
            known_objects=4,
        )
        for i in range(USABLE)
    ]
    # Calibration scans with no round trip: the reader drops them, the replay counts them.
    rows += [
        _scan(START + timedelta(hours=1, minutes=i), photo_source="calibration")
        for i in range(unmeasured)
    ]
    with Session(engine) as session:
        session.add_all(rows)
        session.commit()


def _config(tmp_path: Path, cascade: bool = True) -> Path:
    path = tmp_path / "detection.json"
    models = {
        config.PHONE_MODEL_NAME: {"gflops": 8.7},
        config.SERVER_MODEL_NAME: {"gflops": 257.8},
    }
    document = {
        "input_size": 640,
        "conf_threshold": 0.25,
        "iou_threshold": 0.45,
        "max_detections": 100,
        "pad_value": 114,
        "input_layout": "NCHW",
        "input_range": [0, 1],
        "class_names": ["a"],
        "models": models,
    }
    if cascade:
        document["cascade"] = {
            "threshold": 0.5,
            "rule": "answer locally when image_score >= threshold",
            "objective": "fewest escalations",
            "tolerance": 0.01,
            "split_seed": 1,
            "chosen_on": "2026-12-01",
            "validation_auc": 0.7,
        }
    path.write_text(json.dumps(document))
    return path


def test_run_writes_findings_and_is_reproducible(postgres_engine: Engine, tmp_path: Path) -> None:
    _write_split(postgres_engine, "validation", 1, 0)
    _write_split(postgres_engine, "test", 2, IMAGES)
    _insert_scans(postgres_engine, unmeasured=1)
    settings = _config(tmp_path)
    first_dir, second_dir = tmp_path / "first", tmp_path / "second"
    settings_before = settings.read_bytes()

    curve = run(postgres_engine, settings, first_dir, RESAMPLES)
    run(postgres_engine, settings, second_dir, RESAMPLES)

    assert settings.read_bytes() == settings_before
    assert curve.calibration_scans == USABLE
    assert curve.calibration_left_out == 1
    assert curve.test_images == IMAGES
    assert "## Curve" in (first_dir / REPORT_FILE).read_text()
    for name in (REPORT_FILE, FIGURE_FILE):
        assert (first_dir / name).read_bytes() == (second_dir / name).read_bytes()


def test_missing_test_records_write_nothing(postgres_engine: Engine, tmp_path: Path) -> None:
    _write_split(postgres_engine, "validation", 1, 0)
    _insert_scans(postgres_engine)
    findings = tmp_path / "findings"

    with pytest.raises(MissingDataError) as caught:
        run(postgres_engine, _config(tmp_path), findings, RESAMPLES)

    assert caught.value.sources == ("test records",)
    assert not findings.exists()


def test_too_few_calibration_scans_write_nothing(postgres_engine: Engine, tmp_path: Path) -> None:
    _write_split(postgres_engine, "validation", 1, 0)
    _write_split(postgres_engine, "test", 2, IMAGES)
    findings = tmp_path / "findings"

    with pytest.raises(TooFewScansError):
        run(postgres_engine, _config(tmp_path), findings, RESAMPLES)

    assert not findings.exists()


def test_every_missing_source_is_named(postgres_engine: Engine, tmp_path: Path) -> None:
    _insert_scans(postgres_engine)
    findings = tmp_path / "findings"

    with pytest.raises(MissingDataError) as caught:
        run(postgres_engine, _config(tmp_path, cascade=False), findings, RESAMPLES)

    assert caught.value.sources == (
        "validation records",
        "test records",
        "shipped threshold in the config",
    )
    assert not findings.exists()


def test_missing_validation_records_write_nothing(postgres_engine: Engine, tmp_path: Path) -> None:
    _write_split(postgres_engine, "test", 2, IMAGES)
    _insert_scans(postgres_engine)
    findings = tmp_path / "findings"

    with pytest.raises(MissingDataError) as caught:
        run(postgres_engine, _config(tmp_path), findings, RESAMPLES)

    assert caught.value.sources == ("validation records",)
    assert not findings.exists()
