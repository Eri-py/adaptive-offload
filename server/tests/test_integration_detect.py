"""End-to-end detect test: real non-square JPEG in, response out, one logged row.

The writer is bound to the ephemeral Postgres engine via a dependency override, mirroring
`test_integration_classify.py`.
"""

import io
from functools import partial

import pytest
from common.models import DetectRequest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from api.dependencies.providers import get_detect_logger
from api.services.detection.request_log import log_detect_request

IMAGE_WIDTH = 640
IMAGE_HEIGHT = 480


@pytest.fixture
def jpeg_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (IMAGE_WIDTH, IMAGE_HEIGHT), (90, 140, 60)).save(buffer, format="JPEG")
    return buffer.getvalue()


def test_detect_logs_exactly_one_row(
    app: FastAPI, postgres_engine: Engine, jpeg_bytes: bytes
) -> None:
    app.dependency_overrides[get_detect_logger] = lambda: partial(
        log_detect_request, engine=postgres_engine
    )
    with TestClient(app) as client:
        response = client.post("/detect", content=jpeg_bytes)

    assert response.status_code == 200
    body = response.json()
    assert body["image_width"] == IMAGE_WIDTH
    assert body["image_height"] == IMAGE_HEIGHT
    assert len(body["detections"]) >= 1

    with Session(postgres_engine) as session:
        rows = list(session.scalars(select(DetectRequest)))
    assert len(rows) == 1
    row = rows[0]
    assert body["request_id"] == row.id
    assert row.payload_bytes == len(jpeg_bytes)
    assert row.image_width == body["image_width"]
    assert row.image_height == body["image_height"]
    assert row.num_detections == len(body["detections"])
    assert row.image_score == pytest.approx(body["image_score"])
