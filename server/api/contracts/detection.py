"""Request/response models for the detection endpoint."""

from pydantic import BaseModel


class DetectedObject(BaseModel):
    """One detected object, with its box in original-image pixels."""

    class_index: int
    class_name: str
    confidence: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2


class DetectResponse(BaseModel):
    """All detections for one image plus the model and timing metadata."""

    detections: list[DetectedObject]
    image_score: float
    model_name: str
    gflops: float
    compute_ms: float
    image_width: int
    image_height: int
    # Id of the logged detect_requests row; null when logging failed (it is best-effort).
    request_id: str | None = None
