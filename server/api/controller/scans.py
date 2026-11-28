"""Scan-record endpoint: the phone reports each routed scan for later analysis."""

from typing import Annotated

from fastapi import APIRouter, Depends

from api.contracts.scans import ScanRecordRequest, ScanRecordResponse
from api.dependencies.providers import get_scan_recorder
from api.services.scans.record import ScanRecorder

router = APIRouter()


@router.post("/scans")
def create_scan_record(
    body: ScanRecordRequest,
    record_scan: Annotated[ScanRecorder, Depends(get_scan_recorder)],
) -> ScanRecordResponse:
    # A failed insert is left to propagate as a 500 so the app reports the record as not sent.
    return ScanRecordResponse(id=record_scan(body))
