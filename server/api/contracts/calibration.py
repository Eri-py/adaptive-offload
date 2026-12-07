"""Calibration manifest entries and the image-endpoint response."""

from pydantic import BaseModel


class CalibrationGroundTruth(BaseModel):
    """One ground-truth box, pixel xyxy."""

    class_name: str
    box: tuple[float, float, float, float]


class CalibrationImage(BaseModel):
    """One manifest entry."""

    file: str
    image_id: int
    width: int
    height: int
    ground_truth: list[CalibrationGroundTruth]


class CalibrationManifest(BaseModel):
    """The manifest file: the split seed plus the ordered image list."""

    split_seed: int
    images: list[CalibrationImage]


class CalibrationImageResponse(CalibrationImage):
    """A manifest entry plus its position and the manifest size."""

    index: int
    count: int
