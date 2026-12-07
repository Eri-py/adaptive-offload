from io import BytesIO

import pytest
import torch
from PIL import Image
from torch import nn

from api.services.classification.preprocess import ImageDecodeError
from api.services.detection.detect import detect
from api.services.detection.model import DetectionConfig

_CPU = torch.device("cpu")
_CONFIG = DetectionConfig(
    input_size=640,
    conf_threshold=0.25,
    iou_threshold=0.7,
    max_detections=300,
    pad_value=114,
    class_names=[f"class{i}" for i in range(80)],
    gflops=258.5,
)


class _StubModel(nn.Module):
    """Returns a raw (1, 84, 8400) head output: one anchor with a box and one class score."""

    def __init__(self, box_xywh: tuple[float, float, float, float] | None, score: float) -> None:
        super().__init__()
        self._box = box_xywh
        self._score = score

    def forward(self, batch: torch.Tensor) -> torch.Tensor:
        raw = torch.zeros(1, 84, 8400)
        if self._box is not None:
            raw[0, :4, 0] = torch.tensor(self._box)
            raw[0, 4 + 2, 0] = self._score  # class index 2
        return raw


def _jpeg(width: int, height: int) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (width, height)).save(buffer, format="JPEG")
    return buffer.getvalue()


def test_boxes_are_in_original_pixels_for_a_non_square_image() -> None:
    # 1280x640 -> gain 0.5, scaled to 640x320, pad_h 160. Letterboxed box centred at
    # (320, 320) of size 100x60 -> original centre (640, 320), size 200x120.
    result = detect(_StubModel((320, 320, 100, 60), 0.9), _CONFIG, _jpeg(1280, 640), _CPU)

    assert len(result.detections) == 1
    found = result.detections[0]
    assert found.class_index == 2
    assert found.class_name == "class2"
    assert found.confidence == pytest.approx(0.9)
    assert found.box == pytest.approx((540.0, 260.0, 740.0, 380.0), abs=1.0)
    assert (result.image_width, result.image_height) == (1280, 640)
    assert result.image_score == pytest.approx(0.9)
    assert result.model_name == "yolov8x"
    assert result.gflops == 258.5
    assert result.compute_ms >= 0.0


def test_empty_result_scores_zero() -> None:
    result = detect(_StubModel(None, 0.0), _CONFIG, _jpeg(640, 480), _CPU)

    assert result.detections == []
    assert result.image_score == 0.0


def test_undecodable_bytes_raise_image_decode_error() -> None:
    with pytest.raises(ImageDecodeError):
        detect(_StubModel(None, 0.0), _CONFIG, b"not an image", _CPU)


def test_truncated_jpeg_raises_image_decode_error() -> None:
    with pytest.raises(ImageDecodeError):
        detect(_StubModel(None, 0.0), _CONFIG, _jpeg(640, 480)[:100], _CPU)
