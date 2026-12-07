"""Tests for app startup wiring."""

import pytest
import torch
from fastapi.testclient import TestClient
from torch import nn

from api.core import app as app_module
from tests.conftest import STUB_DETECTION_CONFIG


class CountingModel(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0
        self.last_shape: tuple[int, ...] = ()

    def forward(self, batch: torch.Tensor) -> torch.Tensor:
        self.calls += 1
        self.last_shape = tuple(batch.shape)
        return torch.zeros(batch.shape[0], 200)


class CountingDetector(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0
        self.last_shape: tuple[int, ...] = ()

    def forward(self, batch: torch.Tensor) -> torch.Tensor:
        self.calls += 1
        self.last_shape = tuple(batch.shape)
        return torch.zeros(1, 84, 8400)


def _stub_loaders(monkeypatch: pytest.MonkeyPatch, model: nn.Module, detector: nn.Module) -> None:
    monkeypatch.setattr(app_module, "load_model", lambda _path: model)
    monkeypatch.setattr(app_module, "load_species", lambda _path: ["x"] * 200)
    monkeypatch.setattr(app_module, "load_detection_model", lambda _path: detector)
    monkeypatch.setattr(app_module, "load_detection_config", lambda _path: STUB_DETECTION_CONFIG)


def test_startup_runs_one_warmup_forward_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    model = CountingModel()
    _stub_loaders(monkeypatch, model, CountingDetector())

    with TestClient(app_module.create_app(load_resources=True)):
        assert model.calls == 1
        assert model.last_shape == (1, 3, 224, 224)


def test_startup_warms_up_detection_at_input_size(monkeypatch: pytest.MonkeyPatch) -> None:
    detector = CountingDetector()
    _stub_loaders(monkeypatch, CountingModel(), detector)

    with TestClient(app_module.create_app(load_resources=True)) as client:
        assert detector.calls == 1
        assert detector.last_shape == (1, 3, 640, 640)
        assert client.app.state.detection_model is detector  # type: ignore[attr-defined]


def test_app_includes_detect_route() -> None:
    paths = set(app_module.create_app(load_resources=False).openapi()["paths"])
    assert {"/detect", "/classify", "/health"} <= paths


def test_stubbed_app_does_not_warm_up() -> None:
    model = CountingModel()
    application = app_module.create_app(load_resources=False)
    application.state.model = model

    with TestClient(application):
        assert model.calls == 0


def test_startup_fails_clearly_without_cuda(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("torch.cuda.is_available", lambda: False)

    with pytest.raises(RuntimeError, match="No CUDA GPU"):
        with TestClient(app_module.create_app()):
            pass
