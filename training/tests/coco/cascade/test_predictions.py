from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
from PIL import Image

from coco.cascade.predictions import predict_images
from coco.datagen.simulate.ground_truth import Box

NAMES = {0: "person"}


def _stub_output() -> torch.Tensor:
    """A (1, 84, 8400) head output with one 'person' box centred at (320, 320), 100x100."""
    raw = torch.zeros(1, 84, 8400)
    raw[0, :4, 0] = torch.tensor([320.0, 320.0, 100.0, 100.0])
    raw[0, 4, 0] = 0.9
    return raw


def _write_image(directory: Path, image_id: int) -> None:
    pixels = np.zeros((640, 640, 3), dtype=np.uint8)
    Image.fromarray(pixels).save(directory / f"{image_id:012d}.jpg")


def test_records_carry_stub_detections_score_and_accuracy(tmp_path: Path) -> None:
    _write_image(tmp_path, 7)
    _write_image(tmp_path, 8)
    ground_truth = {7: [Box("person", 270.0, 270.0, 370.0, 370.0)], 8: [Box("dog", 0, 0, 5, 5)]}

    records = predict_images(lambda _: _stub_output(), NAMES, [7, 8], ground_truth, tmp_path)

    assert [r.image_id for r in records] == [7, 8]
    first, second = records
    assert first.detections[0]["class_name"] == "person"
    assert abs(first.detections[0]["confidence"] - 0.9) < 1e-3
    assert abs(first.image_score - 0.9) < 1e-3
    assert first.accuracy == 1.0 and first.num_ground_truth == 1
    assert second.accuracy == 0.0  # the stub's person does not match the dog
    assert all(r.compute_ms >= 0.0 for r in records)


def test_image_without_ground_truth_is_vacuously_accurate(tmp_path: Path) -> None:
    _write_image(tmp_path, 1)
    (record,) = predict_images(lambda _: torch.zeros(1, 84, 8400), NAMES, [1], {}, tmp_path)
    assert (record.detections, record.image_score, record.accuracy) == ([], 0.0, 1.0)
