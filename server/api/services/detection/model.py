"""Loads YOLOv8x and the shared detection settings; both happen once at startup."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import torch
from torch import nn
from ultralytics import YOLO  # type: ignore[attr-defined]

MODEL_NAME = "yolov8x"


@dataclass(frozen=True)
class DetectionConfig:
    """The settings half of `detection.json`, shared with the phone and training."""

    input_size: int
    conf_threshold: float
    iou_threshold: float
    max_detections: int
    pad_value: int
    class_names: list[str]
    gflops: float  # of the server model


def require_cuda() -> torch.device:
    """The CUDA device; no CPU fallback because the reported compute time is a GPU figure."""
    if not torch.cuda.is_available():
        raise RuntimeError(
            "No CUDA GPU available. The server reports GPU compute time, so it refuses "
            "to start on CPU; run it on a machine with a CUDA GPU."
        )
    return torch.device("cuda")


def load_detection_model(weights_path: Path) -> nn.Module:
    """YOLOv8x fused, eval, float32 on CUDA; its forward returns the raw (1, 84, 8400) output."""
    device = require_cuda()
    if not weights_path.exists():
        raise FileNotFoundError(
            f"Missing detection weights at {weights_path}. Set DETECTION_WEIGHTS."
        )
    model = cast(Any, YOLO(str(weights_path)).model).fuse(verbose=False).eval().float()
    model.model[-1].export = True  # raw head output, no NMS: same as training's export
    return cast(nn.Module, model.to(device))


def load_detection_config(config_path: Path) -> DetectionConfig:
    """Reads the shared settings; any cascade block in the file is ignored."""
    if not config_path.exists():
        raise FileNotFoundError(f"Missing detection config at {config_path}. Set DETECTION_CONFIG.")
    raw = cast(dict[str, Any], json.loads(config_path.read_text()))
    return DetectionConfig(
        input_size=int(raw["input_size"]),
        conf_threshold=float(raw["conf_threshold"]),
        iou_threshold=float(raw["iou_threshold"]),
        max_detections=int(raw["max_detections"]),
        pad_value=int(raw["pad_value"]),
        class_names=[str(name) for name in raw["class_names"]],
        gflops=float(raw["models"][MODEL_NAME]["gflops"]),
    )
