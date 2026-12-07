import json
from pathlib import Path

import pytest

from api.services.detection import model as detection_model


def test_load_detection_model_without_cuda_raises(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("torch.cuda.is_available", lambda: False)

    with pytest.raises(RuntimeError, match="No CUDA GPU"):
        detection_model.load_detection_model(tmp_path / "yolov8x.pt")


def test_load_detection_config_reads_shared_settings_and_ignores_cascade(tmp_path: Path) -> None:
    path = tmp_path / "detection.json"
    path.write_text(
        json.dumps(
            {
                "input_size": 640,
                "conf_threshold": 0.25,
                "iou_threshold": 0.7,
                "max_detections": 300,
                "pad_value": 114,
                "class_names": ["person", "bicycle"],
                "models": {"yolov8n": {"gflops": 8.8}, "yolov8x": {"gflops": 258.5}},
                "cascade": {"threshold": 0.5},
            }
        )
    )

    config = detection_model.load_detection_config(path)

    assert config.input_size == 640
    assert config.class_names == ["person", "bicycle"]
    assert config.gflops == 258.5


def test_load_detection_config_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="DETECTION_CONFIG"):
        detection_model.load_detection_config(tmp_path / "missing.json")
