"""Runs both detection models over the validation and test halves and stores per-image records.

The server model (YOLOv8x) runs under PyTorch on CUDA. The phone model (YOLOv8n) runs from the
committed `.tflite` through `litert_torch` on CPU, never from the PyTorch weights, so the stored
detections are what the phone would produce. The phone's `compute_ms` is a desktop CPU figure
and is not used by any later step.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import cast

import numpy as np
import torch
from common.db import get_engine
from dotenv import load_dotenv
from PIL import Image
from sqlalchemy import Engine

from coco.cascade import config, detection_config
from coco.cascade.export import MODEL_FILENAME, load_fused_model
from coco.cascade.pipeline import image_score, letterbox, postprocess, to_boxes
from coco.cascade.split import split_images
from coco.cascade.store import ImageRecord, write_records
from coco.datagen.simulate.ground_truth import Box, load_ground_truth
from coco.datagen.simulate.inference import score_accuracy

SPLIT_NAMES = ("validation", "test")
PROGRESS_EVERY = 250
TFLITE_PATH = config.APP_ASSETS_DIR / MODEL_FILENAME

# Maps a 1x3x640x640 tensor in [0, 1] to the raw (1, 84, 8400) head output.
Runner = Callable[[torch.Tensor], torch.Tensor]


def predict_images(
    run: Runner,
    names: dict[int, str],
    image_ids: list[int],
    ground_truth: dict[int, list[Box]],
    images_dir: Path,
    *,
    on_cuda: bool = False,
    label: str = "",
) -> list[ImageRecord]:
    """Detect, score and time every image in `image_ids`, in order.

    `compute_ms` times only the forward pass, synchronizing CUDA on both sides.
    """
    records = []
    for done, image_id in enumerate(image_ids, start=1):
        with Image.open(images_dir / f"{image_id:012d}.jpg") as image:
            rgb = np.asarray(image.convert("RGB"))
        tensor, ratio_pad = letterbox(rgb)
        if on_cuda:
            torch.cuda.synchronize()
        start = time.perf_counter()
        raw = run(tensor)
        if on_cuda:
            torch.cuda.synchronize()
        compute_ms = (time.perf_counter() - start) * 1000.0
        detections = postprocess(raw, rgb.shape[:2], ratio_pad, names)
        truth = ground_truth.get(image_id, [])
        records.append(
            ImageRecord(
                image_id=image_id,
                detections=[d.to_json() for d in detections],
                image_score=image_score(detections),
                accuracy=score_accuracy(to_boxes(detections), truth),
                num_ground_truth=len(truth),
                compute_ms=compute_ms,
            )
        )
        if done % PROGRESS_EVERY == 0:
            print(f"  {label} {done}/{len(image_ids)}", flush=True)
    return records


def _require_inputs() -> None:
    """Fails with the command that produces anything missing, before any model loads or write."""
    if not TFLITE_PATH.is_file():
        raise FileNotFoundError(
            f"{TFLITE_PATH} not found; run `python -m coco.cascade.export` from training/."
        )
    if not config.SERVER_WEIGHTS_PATH.is_file():
        raise FileNotFoundError(
            f"{config.SERVER_WEIGHTS_PATH} not found; place the YOLOv8x weights there "
            "(this pipeline never downloads weights)."
        )
    for path in (config.ANNOTATIONS_PATH, config.IMAGES_DIR):
        if not path.exists():
            raise FileNotFoundError(
                f"{path} not found; download COCO val2017 images and instances_val2017.json "
                f"into {config.COCO_DIR}."
            )
    if not torch.cuda.is_available():
        raise RuntimeError("No CUDA GPU available; YOLOv8x predictions must run on CUDA.")


def _server_runner() -> Runner:
    model, _ = load_fused_model(config.SERVER_WEIGHTS_PATH)
    model = model.to("cuda")

    def run(tensor: torch.Tensor) -> torch.Tensor:
        with torch.inference_mode():
            output = model(tensor.to("cuda"))
        return cast(torch.Tensor, output[0] if isinstance(output, tuple) else output).cpu()

    return run


def _phone_runner() -> Runner:
    import litert_torch  # type: ignore[import-untyped]  # deferred: heavy, noisy import

    published = litert_torch.load(str(TFLITE_PATH))

    def run(tensor: torch.Tensor) -> torch.Tensor:
        return torch.from_numpy(np.asarray(published(tensor), dtype=np.float32))

    return run


def record_model(
    engine: Engine,
    model_name: str,
    run: Runner,
    names: dict[int, str],
    splits: dict[str, list[int]],
    ground_truth: dict[int, list[Box]],
    on_cuda: bool,
) -> None:
    for split, image_ids in splits.items():
        records = predict_images(
            run,
            names,
            image_ids,
            ground_truth,
            config.IMAGES_DIR,
            on_cuda=on_cuda,
            label=f"{model_name} {split}",
        )
        write_records(engine, config.DATASET_NAME, split, model_name, records)
        print(f"{model_name:<8} {split:<10} {len(records):>6} rows", flush=True)


def main() -> None:
    _require_inputs()
    torch.set_default_device("cpu")
    ground_truth = load_ground_truth(config.ANNOTATIONS_PATH)
    validation_ids, test_ids = split_images(ground_truth, config.SPLIT_SEED)
    splits = dict(zip(SPLIT_NAMES, (validation_ids, test_ids), strict=True))
    class_names = detection_config.read(config.DETECTION_CONFIG_PATH).class_names
    names: dict[int, str] = dict(enumerate(class_names))
    load_dotenv(config.COCO_DIR.parents[1] / ".env")
    engine = get_engine()
    runners: list[tuple[str, Callable[[], Runner], bool]] = [
        (config.PHONE_MODEL_NAME, _phone_runner, False),
        (config.SERVER_MODEL_NAME, _server_runner, True),
    ]
    for model_name, make_runner, on_cuda in runners:
        record_model(engine, model_name, make_runner(), names, splits, ground_truth, on_cuda)


if __name__ == "__main__":
    main()
