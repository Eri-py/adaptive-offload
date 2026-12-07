"""Detection-scan endpoint: the phone reports each routed detection scan for later analysis."""

from typing import Annotated

from fastapi import APIRouter, Depends

from api.contracts.detection_scans import DetectionScanRequest, DetectionScanResponse
from api.dependencies.providers import get_detection_scan_recorder
from api.services.detection_scans.record import DetectionScanRecorder

router = APIRouter()


@router.post("/detection-scans")
def create_detection_scan(
    body: DetectionScanRequest,
    record_scan: Annotated[DetectionScanRecorder, Depends(get_detection_scan_recorder)],
) -> DetectionScanResponse:
    # A failed insert is left to propagate as a 500 so the app reports the record as not sent.
    return DetectionScanResponse(id=record_scan(body))
