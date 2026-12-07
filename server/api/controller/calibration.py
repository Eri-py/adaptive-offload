"""Calibration image endpoints: the phone fetches a fixed image to time on-device and offload."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from api.contracts.calibration import (
    CalibrationImage,
    CalibrationImageResponse,
    CalibrationManifest,
)
from api.dependencies.providers import get_calibration_images_dir, get_calibration_manifest
from api.services.calibration.manifest import CalibrationUnavailableError, read_image_bytes

router = APIRouter()


def _entry_at(manifest: CalibrationManifest, index: int) -> CalibrationImage:
    count = len(manifest.images)
    if index < 0 or index >= count:
        raise HTTPException(
            status_code=404, detail=f"No calibration image {index}; the manifest has {count}"
        )
    return manifest.images[index]


@router.get("/calibration/images/{index}")
def get_calibration_image(
    index: int, manifest: Annotated[CalibrationManifest, Depends(get_calibration_manifest)]
) -> CalibrationImageResponse:
    entry = _entry_at(manifest, index)
    return CalibrationImageResponse(**entry.model_dump(), index=index, count=len(manifest.images))


@router.get("/calibration/images/{index}/jpeg")
def get_calibration_image_jpeg(
    index: int,
    manifest: Annotated[CalibrationManifest, Depends(get_calibration_manifest)],
    images_dir: Annotated[Path, Depends(get_calibration_images_dir)],
) -> Response:
    entry = _entry_at(manifest, index)
    try:
        data = read_image_bytes(images_dir, entry.file)
    except CalibrationUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return Response(content=data, media_type="image/jpeg")
