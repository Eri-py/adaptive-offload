from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from coco.cascade import config, detection_config

_NAMES = ["person", "bicycle"]
_GFLOPS = {"yolov8n": 8.7, "yolov8x": 257.8}


def _write_cascade(path: Path) -> None:
    detection_config.write_cascade(
        path,
        threshold=0.42,
        split_seed=42,
        tolerance=0.01,
        chosen_on=date(2026, 12, 6),
        validation_auc=0.81,
    )


_TEST = detection_config.CascadeTest(
    accuracy_given_up=0.004,
    ci_low=-0.001,
    ci_high=0.009,
    calls_avoided_share=0.37,
    n_images=500,
)


def test_settings_then_cascade_keeps_both(tmp_path: Path) -> None:
    path = tmp_path / "detection.json"
    detection_config.write_settings(path, _NAMES, _GFLOPS)
    _write_cascade(path)
    document = json.loads(path.read_text())
    assert document["cascade"]["threshold"] == 0.42
    assert document["class_names"] == _NAMES
    assert document["input_size"] == config.INPUT_SIZE


def test_rewriting_settings_preserves_cascade(tmp_path: Path) -> None:
    path = tmp_path / "detection.json"
    _write_cascade(path)
    before = json.loads(path.read_text())["cascade"]
    detection_config.write_settings(path, _NAMES, _GFLOPS)
    assert json.loads(path.read_text())["cascade"] == before


def test_writing_cascade_leaves_settings_untouched(tmp_path: Path) -> None:
    path = tmp_path / "detection.json"
    detection_config.write_settings(path, _NAMES, _GFLOPS)
    settings = json.loads(path.read_text())
    _write_cascade(path)
    document = json.loads(path.read_text())
    del document["cascade"]
    assert document == settings


def test_same_input_gives_identical_bytes(tmp_path: Path) -> None:
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    for path in (first, second):
        detection_config.write_settings(path, _NAMES, _GFLOPS)
        _write_cascade(path)
    detection_config.write_settings(second, _NAMES, _GFLOPS)
    assert first.read_bytes() == second.read_bytes()


def test_read_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "detection.json"
    detection_config.write_settings(path, _NAMES, _GFLOPS)
    _write_cascade(path)
    loaded = detection_config.read(path)
    assert loaded.class_names == tuple(_NAMES)
    assert loaded.gflops == _GFLOPS
    assert loaded.input_range == (0, 1)
    assert loaded.cascade is not None
    assert loaded.cascade.chosen_on == date(2026, 12, 6)
    assert loaded.cascade.rule == detection_config.CASCADE_RULE


def test_read_without_cascade_block(tmp_path: Path) -> None:
    path = tmp_path / "detection.json"
    detection_config.write_settings(path, _NAMES, _GFLOPS)
    assert detection_config.read(path).cascade is None


def test_cascade_test_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "detection.json"
    detection_config.write_settings(path, _NAMES, _GFLOPS)
    _write_cascade(path)
    assert detection_config.read(path).cascade.test is None  # type: ignore[union-attr]
    detection_config.write_cascade_test(path, _TEST)
    cascade = detection_config.read(path).cascade
    assert cascade is not None
    assert cascade.test == _TEST


def test_write_cascade_test_keeps_threshold_and_settings(tmp_path: Path) -> None:
    path = tmp_path / "detection.json"
    detection_config.write_settings(path, _NAMES, _GFLOPS)
    _write_cascade(path)
    before = json.loads(path.read_text())
    detection_config.write_cascade_test(path, _TEST)
    after = json.loads(path.read_text())
    assert after["cascade"].pop("test")["n_images"] == 500
    assert after == before


def test_write_cascade_test_requires_cascade_block(tmp_path: Path) -> None:
    path = tmp_path / "detection.json"
    detection_config.write_settings(path, _NAMES, _GFLOPS)
    with pytest.raises(RuntimeError, match="no cascade block"):
        detection_config.write_cascade_test(path, _TEST)


def test_write_cascade_drops_stale_test(tmp_path: Path) -> None:
    path = tmp_path / "detection.json"
    _write_cascade(path)
    detection_config.write_cascade_test(path, _TEST)
    _write_cascade(path)
    assert "test" not in json.loads(path.read_text())["cascade"]
