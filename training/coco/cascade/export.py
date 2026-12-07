"""Exports YOLOv8n to TFLite and writes the shared settings, gated on detection parity."""

from __future__ import annotations

import argparse
import copy
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import numpy as np
import torch
from PIL import Image
from torch import nn
from ultralytics.models import YOLO
from ultralytics.utils.torch_utils import get_flops

from coco.cascade import config, detection_config
from coco.cascade.pipeline import Detection, image_score, letterbox, postprocess
from coco.cascade.split import split_images
from coco.datagen.simulate.ground_truth import load_ground_truth

MODEL_FILENAME = f"{config.PHONE_MODEL_NAME}.tflite"
DEFAULT_PARITY_SAMPLES = 50
MATCH_CONFIDENCE = 0.30
MIN_MATCH_IOU = 0.9
MAX_SCORE_DRIFT = 0.01
_INPUT_SHAPE = (1, 3, config.INPUT_SIZE, config.INPUT_SIZE)


class ParityError(RuntimeError):
    """The TFLite model disagrees with the PyTorch model beyond tolerance."""


@dataclass(frozen=True)
class ParityReport:
    num_images: int
    num_detections: int  # detections at or above MATCH_CONFIDENCE, both models combined
    num_unmatched: int  # of those, with no same-class IoU >= MIN_MATCH_IOU partner
    max_score_drift: float  # worst |image_score difference| across images

    def summary(self) -> str:
        return (
            f"{self.num_images} images, {self.num_detections} detections >= {MATCH_CONFIDENCE}, "
            f"{self.num_unmatched} unmatched at IoU >= {MIN_MATCH_IOU}, "
            f"worst image_score drift {self.max_score_drift:.5f}"
        )


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    inter_w = min(a[2], b[2]) - max(a[0], b[0])
    inter_h = min(a[3], b[3]) - max(a[1], b[1])
    if inter_w <= 0 or inter_h <= 0:
        return 0.0
    inter = inter_w * inter_h
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _count_unmatched(source: list[Detection], other: list[Detection]) -> tuple[int, int]:
    """(confident detections in `source`, those with no same-class match in `other`)."""
    confident = [d for d in source if d.confidence >= MATCH_CONFIDENCE]
    unmatched = sum(
        1
        for d in confident
        if not any(
            o.class_index == d.class_index and _iou(d.box, o.box) >= MIN_MATCH_IOU for o in other
        )
    )
    return len(confident), unmatched


def compare_detections(
    torch_per_image: list[list[Detection]], tflite_per_image: list[list[Detection]]
) -> ParityReport:
    """Compare both models' detections image by image, matching in both directions."""
    total = unmatched = 0
    drift = 0.0
    for expected, actual in zip(torch_per_image, tflite_per_image, strict=True):
        for source, other in ((expected, actual), (actual, expected)):
            count, missing = _count_unmatched(source, other)
            total += count
            unmatched += missing
        drift = max(drift, abs(image_score(expected) - image_score(actual)))
    return ParityReport(len(torch_per_image), total, unmatched, drift)


def require_parity(report: ParityReport, tolerance: float = MAX_SCORE_DRIFT) -> None:
    """Raises `ParityError` unless every detection is matched and score drift is in tolerance."""
    if report.num_unmatched == 0 and report.max_score_drift <= tolerance:
        return
    raise ParityError(f"TFLite parity check failed: {report.summary()} (tolerance {tolerance}).")


def publish_model(edge_model: Any, model_path: Path, verify: Callable[[Path], None]) -> None:
    """Stage the model, run `verify` on the staged file, then move it into place.

    On any failure nothing is left at `model_path` or beside it.
    """
    model_path.parent.mkdir(parents=True, exist_ok=True)
    staging_path = model_path.with_name(model_path.name + ".partial")
    try:
        edge_model.export(str(staging_path))
        verify(staging_path)
        os.replace(staging_path, model_path)
    finally:
        staging_path.unlink(missing_ok=True)


def _validation_images(count: int) -> list[np.ndarray[Any, Any]]:
    validation_ids, _ = split_images(load_ground_truth(config.ANNOTATIONS_PATH), config.SPLIT_SEED)
    images = []
    for image_id in validation_ids[:count]:
        with Image.open(config.IMAGES_DIR / f"{image_id:012d}.jpg") as image:
            images.append(np.asarray(image.convert("RGB")))
    return images


def _detect(
    run: Callable[[torch.Tensor], torch.Tensor],
    images: list[np.ndarray[Any, Any]],
    names: dict[int, str],
) -> list[list[Detection]]:
    results = []
    for image in images:
        tensor, ratio_pad = letterbox(image)
        results.append(postprocess(run(tensor), image.shape[:2], ratio_pad, names))
    return results


def verify_parity(
    staged_path: Path, torch_model: nn.Module, names: dict[int, str], num_samples: int
) -> ParityReport:
    """Reload the staged file and compare it with `torch_model` on validation images."""
    import litert_torch  # type: ignore[import-untyped]  # deferred: heavy, noisy import

    published = litert_torch.load(str(staged_path))  # verify the file we ship
    images = _validation_images(num_samples)

    def run_torch(tensor: torch.Tensor) -> torch.Tensor:
        with torch.no_grad():
            output = torch_model(tensor)
        return cast(torch.Tensor, output[0] if isinstance(output, tuple) else output)

    def run_tflite(tensor: torch.Tensor) -> torch.Tensor:
        return torch.from_numpy(np.asarray(published(tensor), dtype=np.float32))

    report = compare_detections(
        _detect(run_torch, images, names), _detect(run_tflite, images, names)
    )
    require_parity(report)
    return report


def _load_for_export(weights: Path) -> tuple[nn.Module, dict[int, str]]:
    model = cast(Any, YOLO(str(weights)).model).fuse().eval()
    model.model[-1].export = True  # raw (1, 84, 8400) head output, no NMS
    names: dict[int, str] = dict(model.names)
    return cast(nn.Module, model), names


def _gflops(weights: Path) -> float:
    model = cast(Any, YOLO(str(weights)).model)
    return float(get_flops(copy.deepcopy(model), imgsz=config.INPUT_SIZE))  # type: ignore[no-untyped-call]


def export(output_dir: Path, num_parity_samples: int) -> ParityReport:
    """Converts, parity-checks, then publishes the model and settings; nothing lands on failure."""
    import litert_torch  # deferred: heavy, noisy import

    model, names = _load_for_export(config.PHONE_WEIGHTS_PATH)
    class_names = [names[i] for i in range(len(names))]
    gflops = {
        config.PHONE_MODEL_NAME: _gflops(config.PHONE_WEIGHTS_PATH),
        config.SERVER_MODEL_NAME: _gflops(config.SERVER_WEIGHTS_PATH),
    }
    edge_model = litert_torch.convert(model, (torch.randn(*_INPUT_SHAPE),))
    reports: list[ParityReport] = []
    publish_model(
        edge_model,
        output_dir / MODEL_FILENAME,
        lambda staged: reports.append(verify_parity(staged, model, names, num_parity_samples)),
    )
    detection_config.write_settings(output_dir / "detection.json", class_names, gflops)
    return reports[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=config.APP_ASSETS_DIR)
    parser.add_argument("--parity-samples", type=int, default=DEFAULT_PARITY_SAMPLES)
    args = parser.parse_args()
    torch.set_default_device("cpu")
    report = export(args.output_dir, args.parity_samples)
    print(f"Parity: {report.summary()}")
    print(f"Wrote {args.output_dir / MODEL_FILENAME} and {args.output_dir / 'detection.json'}")


if __name__ == "__main__":
    main()
