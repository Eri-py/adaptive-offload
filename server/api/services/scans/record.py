"""Persists one scan record to the `scan_records` table.

Unlike the classify request log this is deliberately not best-effort: persisting is the
endpoint's only job, so any failure propagates and the client reports the record as unsent.
"""

import uuid
from typing import Protocol

from common.db import get_engine
from common.models import ScanRecord
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from api.contracts.scans import ScanRecordRequest

_engine: Engine | None = None


class ScanRecorder(Protocol):
    """The writer signature the scans route calls; mypy checks both sides against it."""

    def __call__(self, record: ScanRecordRequest) -> str: ...


def _lazy_engine() -> Engine:
    """Builds the engine on first use; a failed build is not cached, so a later call retries."""
    global _engine
    if _engine is None:
        _engine = get_engine()
    return _engine


def record_scan(record: ScanRecordRequest, *, engine: Engine | None = None) -> str:
    """Inserts one `scan_records` row and returns its id; raises if the insert fails.

    The id is generated here rather than read back from the row because the instance is
    detached after commit (expire_on_commit). `recorded_at` is left to the model default so the
    server owns the timestamp. `engine` overrides the lazily built `DATABASE_URL` engine (tests).
    """
    record_id = str(uuid.uuid4())
    row = ScanRecord(id=record_id, **record.model_dump())
    with Session(engine or _lazy_engine()) as session:
        session.add(row)
        session.commit()
    return record_id
