from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from coco.cascade.export import (
    ParityError,
    compare_detections,
    publish_model,
    require_parity,
)
from coco.cascade.pipeline import Detection

BOX = (10.0, 10.0, 110.0, 110.0)


def _det(class_index: int = 0, confidence: float = 0.8, box: Any = BOX) -> Detection:
    return Detection(class_index, f"c{class_index}", confidence, box)


def test_identical_detections_pass() -> None:
    report = compare_detections([[_det()]], [[_det()]])
    assert (report.num_detections, report.num_unmatched, report.max_score_drift) == (2, 0, 0.0)
    require_parity(report)


def test_class_mismatch_fails() -> None:
    report = compare_detections([[_det(0)]], [[_det(1)]])
    assert report.num_unmatched == 2
    with pytest.raises(ParityError):
        require_parity(report)


def test_low_iou_fails() -> None:
    shifted = (30.0, 10.0, 130.0, 110.0)  # IoU 0.67
    report = compare_detections([[_det()]], [[_det(box=shifted)]])
    assert report.num_unmatched == 2
    with pytest.raises(ParityError):
        require_parity(report)


def test_unmatched_below_match_confidence_is_ignored() -> None:
    report = compare_detections([[_det(), _det(1, 0.27)]], [[_det()]])
    assert report.num_unmatched == 0


def test_score_drift_over_tolerance_fails() -> None:
    report = compare_detections([[_det(confidence=0.80)]], [[_det(confidence=0.75)]])
    assert report.num_unmatched == 0
    assert report.max_score_drift == pytest.approx(0.05)
    with pytest.raises(ParityError):
        require_parity(report)


def test_small_drift_passes() -> None:
    require_parity(compare_detections([[_det(confidence=0.80)]], [[_det(confidence=0.795)]]))


class _FakeEdgeModel:
    def export(self, path: str) -> None:
        Path(path).write_bytes(b"model")


def test_publish_moves_file_after_verify(tmp_path: Path) -> None:
    target = tmp_path / "out" / "m.tflite"
    publish_model(_FakeEdgeModel(), target, lambda staged: None)
    assert target.read_bytes() == b"model"
    assert [p.name for p in target.parent.iterdir()] == ["m.tflite"]


def test_failed_gate_leaves_no_artifact(tmp_path: Path) -> None:
    target = tmp_path / "m.tflite"

    def failing(staged: Path) -> None:
        assert staged.exists()
        raise ParityError("nope")

    with pytest.raises(ParityError):
        publish_model(_FakeEdgeModel(), target, failing)
    assert list(tmp_path.iterdir()) == []
