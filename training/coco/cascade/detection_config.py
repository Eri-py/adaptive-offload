"""Reader/writer for `detection.json`, the config file shared by training, server and phone.

Plain JSON with snake_case keys. The file has two independently written blocks:
the settings (written by the export step) and `cascade` (written when the
threshold is chosen). Each writer leaves the other block untouched.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from coco.cascade import config

CASCADE_RULE = "answer locally when image_score >= threshold"
CASCADE_OBJECTIVE = "fewest escalations with validation accuracy within tolerance of always-server"

_CASCADE_KEY = "cascade"


@dataclass(frozen=True)
class CascadeTest:
    """Test-split result; `accuracy_given_up` is always-server minus cascade accuracy."""

    accuracy_given_up: float
    ci_low: float
    ci_high: float
    calls_avoided_share: float
    n_images: int


@dataclass(frozen=True)
class CascadeBlock:
    threshold: float
    rule: str
    objective: str
    tolerance: float
    split_seed: int
    chosen_on: date
    validation_auc: float
    test: CascadeTest | None = None


@dataclass(frozen=True)
class DetectionConfig:
    input_size: int
    conf_threshold: float
    iou_threshold: float
    max_detections: int
    pad_value: int
    input_layout: str
    input_range: tuple[float, float]
    class_names: tuple[str, ...]
    gflops: dict[str, float]
    cascade: CascadeBlock | None


def write_settings(path: Path, class_names: list[str], gflops: dict[str, float]) -> None:
    """Write the settings blocks, preserving any existing `cascade` block."""
    document = _load_raw(path)
    document.update(
        {
            "input_size": config.INPUT_SIZE,
            "conf_threshold": config.CONF_THRESHOLD,
            "iou_threshold": config.IOU_THRESHOLD,
            "max_detections": config.MAX_DETECTIONS,
            "pad_value": config.PAD_VALUE,
            "input_layout": "NCHW",
            "input_range": [0, 1],
            "class_names": list(class_names),
            "models": {
                config.PHONE_MODEL_NAME: {"gflops": gflops[config.PHONE_MODEL_NAME]},
                config.SERVER_MODEL_NAME: {"gflops": gflops[config.SERVER_MODEL_NAME]},
            },
        }
    )
    _dump(path, document)


def write_cascade(
    path: Path,
    threshold: float,
    split_seed: int,
    tolerance: float,
    chosen_on: date,
    validation_auc: float,
) -> None:
    """Write the `cascade` block, leaving the settings untouched."""
    if threshold <= 0:
        raise ValueError(f"cascade threshold must be > 0, got {threshold}")
    document = _load_raw(path)
    document[_CASCADE_KEY] = {
        "threshold": threshold,
        "rule": CASCADE_RULE,
        "objective": CASCADE_OBJECTIVE,
        "tolerance": tolerance,
        "split_seed": split_seed,
        "chosen_on": chosen_on.isoformat(),
        "validation_auc": validation_auc,
    }
    _dump(path, document)


def write_cascade_test(path: Path, test: CascadeTest) -> None:
    """Add the test-split figure to the existing `cascade` block."""
    document = _load_raw(path)
    block = document.get(_CASCADE_KEY)
    if block is None:
        raise RuntimeError(f"{path} has no cascade block: run python -m coco.cascade.tune first")
    block["test"] = {
        "accuracy_given_up": test.accuracy_given_up,
        "ci_low": test.ci_low,
        "ci_high": test.ci_high,
        "calls_avoided_share": test.calls_avoided_share,
        "n_images": test.n_images,
    }
    _dump(path, document)


def read(path: Path) -> DetectionConfig:
    """Parse the file; `cascade` is None until the threshold has been chosen."""
    document = json.loads(path.read_text())
    cascade = document.get(_CASCADE_KEY)
    low, high = document["input_range"]
    return DetectionConfig(
        input_size=document["input_size"],
        conf_threshold=document["conf_threshold"],
        iou_threshold=document["iou_threshold"],
        max_detections=document["max_detections"],
        pad_value=document["pad_value"],
        input_layout=document["input_layout"],
        input_range=(low, high),
        class_names=tuple(document["class_names"]),
        gflops={name: model["gflops"] for name, model in document["models"].items()},
        cascade=None if cascade is None else _parse_cascade(cascade),
    )


def _parse_cascade(block: dict[str, Any]) -> CascadeBlock:
    test = block.get("test")
    return CascadeBlock(
        threshold=block["threshold"],
        rule=block["rule"],
        objective=block["objective"],
        tolerance=block["tolerance"],
        split_seed=block["split_seed"],
        chosen_on=date.fromisoformat(block["chosen_on"]),
        validation_auc=block["validation_auc"],
        test=None if test is None else CascadeTest(**test),
    )


def _load_raw(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    document: dict[str, Any] = json.loads(path.read_text())
    return document


def _dump(path: Path, document: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n")
