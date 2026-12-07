"""Runs YOLOv8x on one image, mirroring training's `coco/cascade/pipeline.py` step for step."""

import time
from dataclasses import dataclass
from io import BytesIO

import numpy as np
import numpy.typing as npt
import torch
from PIL import Image, UnidentifiedImageError
from torch import nn
from ultralytics.data.augment import LetterBox
from ultralytics.utils import nms, ops

from api.services.detection.model import MODEL_NAME, DetectionConfig


class ImageDecodeError(ValueError):
    """The request body is not a decodable image."""


@dataclass(frozen=True)
class Detection:
    class_index: int
    class_name: str
    confidence: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 in original-image pixels


@dataclass(frozen=True)
class DetectionResult:
    detections: list[Detection]
    image_score: float  # mean detection confidence, 0.0 when nothing was found
    compute_ms: float  # forward pass only
    model_name: str
    gflops: float
    image_width: int
    image_height: int


def _decode_rgb(image_bytes: bytes) -> npt.NDArray[np.uint8]:
    try:
        image = Image.open(BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise ImageDecodeError("Request body is not a decodable image.") from error
    return np.asarray(image, dtype=np.uint8)


def _letterbox(
    image_rgb: npt.NDArray[np.uint8], config: DetectionConfig
) -> tuple[torch.Tensor, tuple[tuple[float], tuple[float, float]]]:
    """A 1x3xSxS float tensor in [0, 1] plus the (gain, pad) `scale_boxes` needs."""
    size = config.input_size
    height, width = image_rgb.shape[:2]
    boxed = LetterBox(
        new_shape=(size, size), auto=False, center=True, padding_value=config.pad_value
    )(image=image_rgb)
    assert isinstance(boxed, np.ndarray)
    # LetterBox does not return its gain/pad, so recompute them as training does.
    gain = min(size / height, size / width)
    pad_w = round((size - round(width * gain)) / 2 - 0.1)
    pad_h = round((size - round(height * gain)) / 2 - 0.1)
    chw = np.ascontiguousarray(boxed.transpose(2, 0, 1))
    tensor = torch.from_numpy(chw).float().div_(255.0).unsqueeze(0)
    return tensor, ((gain,), (float(pad_w), float(pad_h)))


def detect(
    model: nn.Module, config: DetectionConfig, image_bytes: bytes, device: torch.device
) -> DetectionResult:
    """Detects objects in one encoded image; `compute_ms` times only the forward pass."""
    image_rgb = _decode_rgb(image_bytes)
    height, width = image_rgb.shape[:2]
    tensor, ratio_pad = _letterbox(image_rgb, config)
    batch = tensor.to(device)
    on_cuda = device.type == "cuda"
    with torch.inference_mode():
        # CUDA kernels launch asynchronously, so sync on both sides or the timing is meaningless.
        if on_cuda:
            torch.cuda.synchronize(device)
        start = time.perf_counter()
        raw = model(batch)
        if on_cuda:
            torch.cuda.synchronize(device)
        compute_ms = (time.perf_counter() - start) * 1000.0

        kept = nms.non_max_suppression(
            raw,
            conf_thres=config.conf_threshold,
            iou_thres=config.iou_threshold,
            max_det=config.max_detections,
        )[0]
        detections: list[Detection] = []
        if kept.shape[0] > 0:
            size = (config.input_size, config.input_size)
            boxes = ops.scale_boxes(size, kept[:, :4].clone(), (height, width), ratio_pad)
            for box, confidence, class_id in zip(
                boxes.tolist(), kept[:, 4].tolist(), kept[:, 5].tolist(), strict=True
            ):
                class_index = int(class_id)
                x1, y1, x2, y2 = box
                detections.append(
                    Detection(
                        class_index, config.class_names[class_index], confidence, (x1, y1, x2, y2)
                    )
                )

    score = sum(d.confidence for d in detections) / len(detections) if detections else 0.0
    return DetectionResult(
        detections=detections,
        image_score=score,
        compute_ms=compute_ms,
        model_name=MODEL_NAME,
        gflops=config.gflops,
        image_width=width,
        image_height=height,
    )
