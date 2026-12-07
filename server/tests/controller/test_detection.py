"""Tests for POST /detect against the stubbed app."""

import io
from functools import partial

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine

from api.dependencies.providers import get_detect_logger, get_loaded_detection_model
from api.services.detection.request_log import log_detect_request

JPEG_HEADERS = {"Content-Type": "image/jpeg"}


def _jpeg(width: int, height: int) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (120, 80, 40)).save(buffer, format="JPEG")
    return buffer.getvalue()


def test_detect_returns_full_payload(client: TestClient) -> None:
    response = client.post("/detect", content=_jpeg(640, 480), headers=JPEG_HEADERS)

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["detections"]) == 1
    found = payload["detections"][0]
    assert found["class_index"] == 2
    assert found["class_name"] == "class2"
    assert found["confidence"] == pytest.approx(0.9)
    assert len(found["box"]) == 4
    assert payload["image_score"] == pytest.approx(0.9)
    assert payload["model_name"] == "yolov8x"
    assert payload["gflops"] == 258.5
    assert payload["compute_ms"] >= 0.0
    assert (payload["image_width"], payload["image_height"]) == (640, 480)
    assert payload["request_id"] is None  # the shared no-op logger returns None


def test_non_image_body_returns_400(client: TestClient) -> None:
    response = client.post("/detect", content=b"not an image", headers=JPEG_HEADERS)

    assert response.status_code == 400
    assert "decode" in response.json()["detail"].lower()


def test_missing_model_returns_503(app: FastAPI) -> None:
    app.dependency_overrides[get_loaded_detection_model] = lambda: None
    with TestClient(app) as client:
        response = client.post("/detect", content=_jpeg(64, 64), headers=JPEG_HEADERS)

    assert response.status_code == 503


def test_logger_failure_does_not_break_the_response(app: FastAPI) -> None:
    dead_engine = create_engine(
        "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none", connect_args={"connect_timeout": 1}
    )
    app.dependency_overrides[get_detect_logger] = lambda: partial(
        log_detect_request, engine=dead_engine
    )
    with TestClient(app) as client:
        response = client.post("/detect", content=_jpeg(64, 64), headers=JPEG_HEADERS)

    assert response.status_code == 200
    assert response.json()["request_id"] is None
    assert len(response.json()["detections"]) == 1


def test_logged_id_is_returned(app: FastAPI) -> None:
    app.dependency_overrides[get_detect_logger] = lambda: lambda *args, **kwargs: "row-id"
    with TestClient(app) as client:
        response = client.post("/detect", content=_jpeg(64, 64), headers=JPEG_HEADERS)

    assert response.json()["request_id"] == "row-id"
