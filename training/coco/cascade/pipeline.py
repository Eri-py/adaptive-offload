"""Pure letterbox / postprocess / scoring steps shared by every cascade training step.

Uses ultralytics' own ops around a bare forward pass so the training code, the
server and the phone all preprocess and postprocess identically.
"""

from __future__ import annotations

from typing import Any, NamedTuple

import numpy as np
import numpy.typing as npt
import torch
from ultralytics.data.augment import LetterBox
from ultralytics.utils import nms, ops

from coco.cascade.config import (
    CONF_THRESHOLD,
    INPUT_SIZE,
    IOU_THRESHOLD,
    MAX_DETECTIONS,
    PAD_VALUE,
)
from coco.datagen.simulate.ground_truth import Box

# ((gain,), (pad_w, pad_h)): the form `ops.scale_boxes` accepts.
RatioPad = tuple[tuple[float], tuple[float, float]]


class Detection(NamedTuple):
    """One detected object, with its box in original-image pixels."""

    class_index: int
    class_name: str
    confidence: float
    box: tuple[float, float, float, float]

    def to_json(self) -> dict[str, Any]:
        """The JSONB shape stored in `DetectionPrediction.detections`."""
        return {
            "class_index": self.class_index,
            "class_name": self.class_name,
            "confidence": self.confidence,
            "box": list(self.box),
        }


def letterbox(image_rgb: npt.NDArray[np.uint8]) -> tuple[torch.Tensor, RatioPad]:
    """Pad-resize an RGB uint8 HxWx3 image to a 1x3x640x640 float tensor in [0, 1]."""
    height, width = image_rgb.shape[:2]
    boxed = LetterBox(
        new_shape=(INPUT_SIZE, INPUT_SIZE), auto=False, center=True, padding_value=PAD_VALUE
    )(image=image_rgb)
    assert isinstance(boxed, np.ndarray)
    gain = min(INPUT_SIZE / height, INPUT_SIZE / width)
    pad_w = round((INPUT_SIZE - round(width * gain)) / 2 - 0.1)
    pad_h = round((INPUT_SIZE - round(height * gain)) / 2 - 0.1)
    # Contiguous copy: the transpose is a non-contiguous view.
    chw = np.ascontiguousarray(boxed.transpose(2, 0, 1))
    tensor = torch.from_numpy(chw).float().div_(255.0).unsqueeze(0)
    return tensor, ((gain,), (float(pad_w), float(pad_h)))


def postprocess(
    raw: torch.Tensor,
    original_hw: tuple[int, int],
    ratio_pad: RatioPad,
    names: dict[int, str],
) -> list[Detection]:
    """Turn the raw (1, 84, 8400) head output into detections in original pixels."""
    kept = nms.non_max_suppression(
        raw,
        conf_thres=CONF_THRESHOLD,
        iou_thres=IOU_THRESHOLD,
        max_det=MAX_DETECTIONS,
    )[0]
    if kept.shape[0] == 0:
        return []
    boxes = ops.scale_boxes((INPUT_SIZE, INPUT_SIZE), kept[:, :4].clone(), original_hw, ratio_pad)
    detections: list[Detection] = []
    for (x1, y1, x2, y2), confidence, class_id in zip(
        boxes.tolist(), kept[:, 4].tolist(), kept[:, 5].tolist(), strict=True
    ):
        class_index = int(class_id)
        detections.append(Detection(class_index, names[class_index], confidence, (x1, y1, x2, y2)))
    return detections


def image_score(detections: list[Detection]) -> float:
    """The image-level confidence: mean detection confidence, 0.0 when nothing was found."""
    if not detections:
        return 0.0
    return sum(d.confidence for d in detections) / len(detections)


def to_boxes(detections: list[Detection]) -> list[Box]:
    """Convert detections to the `Box` shape `score_accuracy` consumes."""
    return [Box(d.class_name, *d.box) for d in detections]
