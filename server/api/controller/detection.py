"""Detect endpoint: raw image body in, YOLOv8x detections out."""

import time
from typing import Annotated

import torch
from fastapi import APIRouter, Depends, HTTPException
from torch import nn

from api.contracts.detection import DetectedObject, DetectResponse
from api.dependencies.providers import (
    get_detect_logger,
    get_detection_config,
    get_detection_device,
    get_detection_model,
    get_raw_body,
    get_request_start,
)
from api.services.classification.preprocess import ImageDecodeError
from api.services.detection.detect import detect
from api.services.detection.model import DetectionConfig
from api.services.detection.request_log import DetectRequestLogger

router = APIRouter()


@router.post("/detect")
def detect_objects(
    # started_at must stay the first parameter: dependencies resolve in signature order (behaviour,
    # not contract), and it must be stamped before get_raw_body reads the request body.
    started_at: Annotated[float, Depends(get_request_start)],
    body: Annotated[bytes, Depends(get_raw_body)],
    model: Annotated[nn.Module, Depends(get_detection_model)],
    config: Annotated[DetectionConfig, Depends(get_detection_config)],
    device: Annotated[torch.device, Depends(get_detection_device)],
    log_request: Annotated[DetectRequestLogger, Depends(get_detect_logger)],
) -> DetectResponse:
    try:
        result = detect(model, config, body, device)
    except ImageDecodeError as error:
        raise HTTPException(status_code=400, detail=f"Could not decode image: {error}") from error
    request_id = log_request(
        result,
        payload_bytes=len(body),
        total_ms=(time.perf_counter() - started_at) * 1000,
    )
    return DetectResponse(
        detections=[
            DetectedObject(
                class_index=d.class_index,
                class_name=d.class_name,
                confidence=d.confidence,
                box=d.box,
            )
            for d in result.detections
        ],
        image_score=result.image_score,
        model_name=result.model_name,
        gflops=result.gflops,
        compute_ms=result.compute_ms,
        image_width=result.image_width,
        image_height=result.image_height,
        request_id=request_id,
    )
