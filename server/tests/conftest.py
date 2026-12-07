"""Shared fixtures for `server/tests/`.

The `client` fixture swaps the model/species providers for a stub so no test
needs a GPU or the 335 MB checkpoint. `postgres_engine` mirrors
`database/tests/conftest.py` (scoped CLAUDE.md exception: ephemeral test DBs only).
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
import torch
from common.testing import ephemeral_postgres_database
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from torch import nn

from api.core.app import create_app
from api.dependencies.providers import (
    get_detect_logger,
    get_detection_config,
    get_detection_scan_recorder,
    get_loaded_detection_model,
    get_loaded_model,
    get_request_logger,
    get_scan_recorder,
    get_species,
)
from api.services.detection.model import DetectionConfig

load_dotenv(Path(__file__).resolve().parent.parent.parent / "database" / ".env")

NUM_CLASSES = 200


class StubModel(nn.Module):
    """Returns fixed logits peaked at class 7, regardless of input."""

    def forward(self, batch: torch.Tensor) -> torch.Tensor:
        logits = torch.zeros(batch.shape[0], NUM_CLASSES)
        logits[:, 7] = 5.0
        logits[:, 3] = 3.0
        logits[:, 11] = 1.0
        return logits


class StubDetector(nn.Module):
    """Returns a raw (1, 84, 8400) head output with one confident box on class 2."""

    def forward(self, batch: torch.Tensor) -> torch.Tensor:
        raw = torch.zeros(1, 84, 8400)
        raw[0, :4, 0] = torch.tensor([320.0, 320.0, 100.0, 60.0])  # cx, cy, w, h at 640
        raw[0, 4 + 2, 0] = 0.9
        return raw


STUB_DETECTION_CONFIG = DetectionConfig(
    input_size=640,
    conf_threshold=0.25,
    iou_threshold=0.7,
    max_detections=300,
    pad_value=114,
    class_names=[f"class{i}" for i in range(80)],
    gflops=258.5,
)


@pytest.fixture
def stub_species() -> list[str]:
    return [f"Species {index}" for index in range(NUM_CLASSES)]


@pytest.fixture
def app(stub_species: list[str]) -> FastAPI:
    application = create_app(load_resources=False)
    stub = StubModel().eval()
    application.dependency_overrides[get_loaded_model] = lambda: stub
    application.dependency_overrides[get_species] = lambda: stub_species
    # No-op by default so no test can write to a real database via DATABASE_URL.
    application.dependency_overrides[get_request_logger] = lambda: lambda *args, **kwargs: None
    detector = StubDetector().eval()
    application.dependency_overrides[get_loaded_detection_model] = lambda: detector
    application.dependency_overrides[get_detection_config] = lambda: STUB_DETECTION_CONFIG
    application.dependency_overrides[get_detect_logger] = lambda: lambda *args, **kwargs: None
    # Same for scan records: a test hitting POST /scans must never touch a real database.
    application.dependency_overrides[get_scan_recorder] = lambda: lambda record: "stub-scan-id"
    application.dependency_overrides[get_detection_scan_recorder] = lambda: (
        lambda record: "stub-detection-scan-id"
    )
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def postgres_engine() -> Iterator[Engine]:
    """Function-scoped engine bound to a fresh, uniquely-named ephemeral test DB."""
    admin_url = os.environ.get("POSTGRES_ADMIN_URL")
    if not admin_url:
        raise RuntimeError(
            "POSTGRES_ADMIN_URL is not set. Add it to database/.env "
            "(a Postgres admin connection string pointed at the 'postgres' database)."
        )
    with ephemeral_postgres_database(admin_url) as engine:
        yield engine
