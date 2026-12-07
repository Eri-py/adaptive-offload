from __future__ import annotations

import numpy as np
import pytest
import torch
from ultralytics.utils import ops

from coco.cascade.config import INPUT_SIZE
from coco.cascade.pipeline import Detection, image_score, letterbox, postprocess, to_boxes
from coco.datagen.simulate.ground_truth import Box

_NAMES = {0: "person", 1: "bicycle"}


def _raw(rows: list[tuple[float, float, float, float, int, float]]) -> torch.Tensor:
    """Build a (1, 84, 8400) head output; each row is (cx, cy, w, h, class, score)."""
    raw = torch.zeros(1, 84, 8400)
    for i, (cx, cy, w, h, class_id, score) in enumerate(rows):
        raw[0, :4, i] = torch.tensor([cx, cy, w, h])
        raw[0, 4 + class_id, i] = score
    return raw


def test_letterbox_output_shape_range_and_padding() -> None:
    image = np.full((480, 640, 3), 255, dtype=np.uint8)
    tensor, ((gain,), (pad_w, pad_h)) = letterbox(image)
    assert tensor.shape == (1, 3, INPUT_SIZE, INPUT_SIZE)
    assert tensor.dtype == torch.float32
    assert 0.0 <= float(tensor.min()) and float(tensor.max()) <= 1.0
    assert gain == 1.0
    assert (pad_w, pad_h) == (0.0, 80.0)
    assert float(tensor[0, 0, 0, 0]) == pytest.approx(114 / 255)
    assert float(tensor[0, 0, 320, 320]) == 1.0


def test_letterbox_keeps_channel_order() -> None:
    image = np.zeros((640, 640, 3), dtype=np.uint8)
    image[..., 0] = 200
    tensor, _ = letterbox(image)
    assert float(tensor[0, 0, 100, 100]) == pytest.approx(200 / 255)
    assert float(tensor[0, 2, 100, 100]) == 0.0


def test_box_round_trips_through_letterbox_and_scale_boxes() -> None:
    height, width = 480, 800
    _, ratio_pad = letterbox(np.zeros((height, width, 3), dtype=np.uint8))
    (gain,), (pad_w, pad_h) = ratio_pad
    original = torch.tensor([[100.0, 50.0, 300.0, 200.0]])
    boxed = original * gain + torch.tensor([pad_w, pad_h, pad_w, pad_h])
    restored = torch.as_tensor(
        ops.scale_boxes((INPUT_SIZE, INPUT_SIZE), boxed, (height, width), ratio_pad)
    )
    assert torch.allclose(restored, original, atol=1.0)


def test_postprocess_drops_low_confidence_and_maps_to_original_pixels() -> None:
    height, width = 480, 640
    _, ratio_pad = letterbox(np.zeros((height, width, 3), dtype=np.uint8))
    # Pad is 80 on y, gain 1: letterbox box (100,180)-(200,280) is original (100,100)-(200,200).
    raw = _raw([(150, 230, 100, 100, 0, 0.9), (400, 400, 50, 50, 1, 0.1)])
    detections = postprocess(raw, (height, width), ratio_pad, _NAMES)
    assert len(detections) == 1
    only = detections[0]
    assert (only.class_index, only.class_name) == (0, "person")
    assert only.confidence == pytest.approx(0.9)
    assert only.box == pytest.approx((100.0, 100.0, 200.0, 200.0), abs=1.0)


def test_postprocess_suppresses_overlapping_same_class_boxes() -> None:
    _, ratio_pad = letterbox(np.zeros((640, 640, 3), dtype=np.uint8))
    raw = _raw([(300, 300, 100, 100, 0, 0.9), (302, 302, 100, 100, 0, 0.8)])
    detections = postprocess(raw, (640, 640), ratio_pad, _NAMES)
    assert [d.confidence for d in detections] == [pytest.approx(0.9)]


def test_postprocess_with_no_candidates_returns_empty() -> None:
    _, ratio_pad = letterbox(np.zeros((640, 640, 3), dtype=np.uint8))
    assert postprocess(torch.zeros(1, 84, 8400), (640, 640), ratio_pad, _NAMES) == []


def test_image_score_is_zero_when_empty_and_mean_otherwise() -> None:
    assert image_score([]) == 0.0
    detections = [
        Detection(0, "person", 0.5, (0, 0, 1, 1)),
        Detection(1, "bicycle", 0.9, (0, 0, 1, 1)),
    ]
    assert image_score(detections) == pytest.approx(0.7)


def test_to_boxes_and_to_json() -> None:
    detection = Detection(0, "person", 0.5, (1.0, 2.0, 3.0, 4.0))
    assert to_boxes([detection]) == [Box("person", 1.0, 2.0, 3.0, 4.0)]
    assert detection.to_json() == {
        "class_index": 0,
        "class_name": "person",
        "confidence": 0.5,
        "box": [1.0, 2.0, 3.0, 4.0],
    }
