"""FastAPI dependency providers; tests override these to inject a stub model."""

import time
from typing import Annotated

import torch
from fastapi import Depends, HTTPException, Request
from torch import nn

from api.services.classification.request_log import RequestLogger, log_classify_request
from api.services.detection.model import DetectionConfig
from api.services.detection.request_log import DetectRequestLogger, log_detect_request
from api.services.detection_scans.record import (
    DetectionScanRecorder,
    record_detection_scan,
)
from api.services.scans.record import ScanRecorder, record_scan


def get_loaded_model(request: Request) -> nn.Module | None:
    """The startup-loaded model, or None if startup has not populated it."""
    model: nn.Module | None = getattr(request.app.state, "model", None)
    return model


def get_species(request: Request) -> list[str]:
    """The startup-loaded species list (empty if startup has not populated it)."""
    species: list[str] = getattr(request.app.state, "species", [])
    return species


def get_required_model(model: Annotated[nn.Module | None, Depends(get_loaded_model)]) -> nn.Module:
    """The loaded model, or HTTP 503 so callers never hit an attribute error on None."""
    if model is None:
        raise HTTPException(status_code=503, detail="Model is not loaded yet")
    return model


def get_device(model: Annotated[nn.Module, Depends(get_required_model)]) -> torch.device:
    """The model's device; parameterless stub models fall back to CPU."""
    parameter = next(model.parameters(), None)
    return parameter.device if parameter is not None else torch.device("cpu")


async def get_raw_body(request: Request) -> bytes:
    """Raw request bytes; avoids a multipart envelope so payload size matches the image."""
    return await request.body()


def get_request_start() -> float:
    """Monotonic timestamp taken when dependency resolution begins (before the body is read)."""
    return time.perf_counter()


def get_request_logger() -> RequestLogger:
    """The best-effort request-log writer; tests override it to bind an ephemeral engine."""
    return log_classify_request


def get_scan_recorder() -> ScanRecorder:
    """The scan-record writer (raises on failure); tests override it to bind an ephemeral engine."""
    return record_scan


def get_loaded_detection_model(request: Request) -> nn.Module | None:
    """The startup-loaded YOLOv8x, or None if startup has not populated it."""
    model: nn.Module | None = getattr(request.app.state, "detection_model", None)
    return model


def get_detection_model(
    model: Annotated[nn.Module | None, Depends(get_loaded_detection_model)],
) -> nn.Module:
    """The loaded detection model, or HTTP 503 so callers never hit an attribute error on None."""
    if model is None:
        raise HTTPException(status_code=503, detail="Detection model is not loaded yet")
    return model


def get_detection_config(request: Request) -> DetectionConfig:
    """The startup-loaded detection settings, or HTTP 503 if startup has not populated them."""
    config: DetectionConfig | None = getattr(request.app.state, "detection_config", None)
    if config is None:
        raise HTTPException(status_code=503, detail="Detection config is not loaded yet")
    return config


def get_detection_device(model: Annotated[nn.Module, Depends(get_detection_model)]) -> torch.device:
    """The detection model's device; parameterless stub models fall back to CPU."""
    parameter = next(model.parameters(), None)
    return parameter.device if parameter is not None else torch.device("cpu")


def get_detect_logger() -> DetectRequestLogger:
    """The best-effort detect-log writer; tests override it to bind an ephemeral engine."""
    return log_detect_request


def get_detection_scan_recorder() -> DetectionScanRecorder:
    """The detection-scan writer (raises on failure); tests override it to bind a test engine."""
    return record_detection_scan
