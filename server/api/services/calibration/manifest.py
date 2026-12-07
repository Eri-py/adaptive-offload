"""Loads the calibration manifest (the fixed image list the phone times against)."""

import json
from functools import cache
from pathlib import Path

from api.contracts.calibration import CalibrationManifest

MANIFEST_COMMAND = "python -m coco.cascade.calibration_manifest (run from training/)"


class CalibrationUnavailableError(Exception):
    """The manifest or one of its images is missing or unreadable; the message names the fix."""


@cache
def load_manifest(path: Path) -> CalibrationManifest:
    """Reads and caches the manifest on first use. Failures raise and are never cached, so
    creating the file later takes effect without a server restart."""
    try:
        return CalibrationManifest.model_validate(json.loads(path.read_text()))
    except (OSError, ValueError) as error:
        raise CalibrationUnavailableError(
            f"Calibration manifest unavailable at {path} ({error}); "
            f"create it with: {MANIFEST_COMMAND}"
        ) from error


def read_image_bytes(images_dir: Path, file: str) -> bytes:
    """The JPEG bytes for a manifest entry, or CalibrationUnavailableError if absent."""
    path = images_dir / file
    try:
        return path.read_bytes()
    except OSError as error:
        raise CalibrationUnavailableError(
            f"Calibration image missing at {path}; the COCO val2017 images must be present "
            f"in {images_dir} (manifest created with: {MANIFEST_COMMAND})"
        ) from error
