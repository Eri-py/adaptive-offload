"""Persists one detection scan to the `detection_scans` table.

Like the scan record this is deliberately not best-effort: persisting is the endpoint's only
job, so any failure propagates and the client reports the record as unsent.
"""

import uuid
from typing import Protocol

from common.db import get_engine
from common.models import DetectionScan
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from api.contracts.detection_scans import DetectionScanRequest

_engine: Engine | None = None


class DetectionScanRecorder(Protocol):
    """The writer signature the route calls; mypy checks both sides against it."""

    def __call__(self, record: DetectionScanRequest) -> str: ...


def _lazy_engine() -> Engine:
    """Builds the engine on first use; a failed build is not cached, so a later call retries."""
    global _engine
    if _engine is None:
        _engine = get_engine()
    return _engine


def record_detection_scan(record: DetectionScanRequest, *, engine: Engine | None = None) -> str:
    """Inserts one `detection_scans` row and returns its id; raises if the insert fails.

    The id is generated here because the instance is detached after commit (expire_on_commit);
    `recorded_at` is left to the model default so the server owns the timestamp. `engine`
    overrides the lazily built `DATABASE_URL` engine (tests).
    """
    record_id = str(uuid.uuid4())
    row = DetectionScan(id=record_id, **record.model_dump())
    with Session(engine or _lazy_engine()) as session:
        session.add(row)
        session.commit()
    return record_id
