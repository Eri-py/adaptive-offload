"""Best-effort logging of each detect request to the `detect_requests` table.

Logging must never break a response: any failure (unreachable database, missing
table, bad or unset URL) is logged as a warning and swallowed.
"""

import logging
import uuid
from typing import Protocol

from common.db import get_engine
from common.models import DetectRequest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from api.services.detection.detect import DetectionResult

logger = logging.getLogger(__name__)

_engine: Engine | None = None


class DetectRequestLogger(Protocol):
    """The writer signature the detect route calls; mypy checks both sides against it."""

    def __call__(
        self, result: DetectionResult, *, payload_bytes: int, total_ms: float
    ) -> str | None: ...


def _lazy_engine() -> Engine:
    """Builds the engine on first use; a failed build is not cached, so a later call retries."""
    global _engine
    if _engine is None:
        _engine = get_engine()
    return _engine


def log_detect_request(
    result: DetectionResult,
    *,
    payload_bytes: int,
    total_ms: float,
    engine: Engine | None = None,
) -> str | None:
    """Inserts one `detect_requests` row and returns its id; never raises.

    Returns None when the insert failed. The id is generated here rather than read back from the
    row because the instance is detached after commit (expire_on_commit).

    `total_ms` is the handler span from the start of dependency resolution to just before this
    insert; `result.compute_ms` is the forward pass only.
    `engine` overrides the lazily built `DATABASE_URL` engine (used by tests).
    """
    try:
        request_id = str(uuid.uuid4())
        row = DetectRequest(
            id=request_id,
            payload_bytes=payload_bytes,
            image_width=result.image_width,
            image_height=result.image_height,
            num_detections=len(result.detections),
            image_score=result.image_score,
            compute_ms=result.compute_ms,
            total_ms=total_ms,
        )
        with Session(engine or _lazy_engine()) as session:
            session.add(row)
            session.commit()
        return request_id
    except Exception as error:  # noqa: BLE001 - best-effort by design: never fail the response
        logger.warning("Failed to log detect request: %s", error)
        return None
