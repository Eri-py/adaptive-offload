"""Writes the reference fixture the app's TypeScript postprocess is tested against.

For each bundled sample the committed `.tflite` runs through `litert_torch` exactly as in
`predictions._phone_runner`. The fixture keeps only the raw head columns whose best class score is
above the confidence floor (all the NMS can ever see), plus the Python detections, image score and
found-of-known tally the TypeScript port must reproduce.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image

from coco.cascade import config, detection_config
from coco.cascade.config import CONF_THRESHOLD, INPUT_SIZE
from coco.cascade.pipeline import (
    Detection,
    RatioPad,
    image_score,
    letterbox,
    postprocess,
    to_boxes,
)
from coco.cascade.predictions import Runner, _phone_runner
from coco.cascade.samples import SAMPLES_FILE
from coco.datagen.simulate.ground_truth import Box
from coco.datagen.simulate.inference import score_accuracy

FIXTURE_PATH = (
    Path(__file__).resolve().parents[3] / "app" / "tests" / "fixtures" / "detection-reference.json"
)
_BOX_VALUES = 4


def letterbox_pads(width: int, height: int) -> dict[str, int]:
    """The four integer pads ultralytics' centred `LetterBox` adds (non-auto, scale-up allowed)."""
    gain = min(INPUT_SIZE / height, INPUT_SIZE / width)
    pad_w = INPUT_SIZE - round(width * gain)
    pad_h = INPUT_SIZE - round(height * gain)
    return {
        "top": round(pad_h / 2 - 0.1),
        "bottom": round(pad_h / 2 + 0.1),
        "left": round(pad_w / 2 - 0.1),
        "right": round(pad_w / 2 + 0.1),
    }


def sparsify(raw: torch.Tensor, conf: float) -> list[dict[str, Any]]:
    """Keep the anchors of a (1, 84, N) head output whose best class score is > `conf`."""
    scores = raw[0, _BOX_VALUES:, :].max(dim=0).values
    indices = torch.nonzero(scores > conf).flatten().tolist()
    values = raw[0].to(torch.float32)
    return [{"index": int(i), "values": values[:, i].tolist()} for i in indices]


def densify(columns: list[dict[str, Any]], shape: torch.Size) -> torch.Tensor:
    """Rebuild a zero-filled head output holding only the stored columns."""
    dense = torch.zeros(shape, dtype=torch.float32)
    for column in columns:
        dense[0, :, column["index"]] = torch.tensor(column["values"], dtype=torch.float32)
    return dense


def count_matched(predicted: list[Box], truth: list[Box]) -> int:
    """Ground-truth boxes `score_accuracy` counts as matched (same class, IoU >= 0.5)."""
    return sum(score_accuracy(predicted, [box]) == 1.0 for box in truth)


def build_entry(
    sample: dict[str, Any],
    raw: torch.Tensor,
    ratio_pad: RatioPad,
    names: dict[int, str],
    conf: float = CONF_THRESHOLD,
) -> dict[str, Any]:
    """One fixture element; asserts the sparse columns reproduce the full postprocess."""
    width, height = sample["width"], sample["height"]
    columns = sparsify(raw, conf)
    detections = postprocess(raw, (height, width), ratio_pad, names)
    from_sparse = postprocess(densify(columns, raw.shape), (height, width), ratio_pad, names)
    if from_sparse != detections:
        raise AssertionError(f"{sample['file']}: sparse columns change the postprocess result")
    truth = [Box(g["class_name"], *g["box"]) for g in sample["ground_truth"]]
    predicted = to_boxes(detections)
    found = count_matched(predicted, truth)
    if truth and found / len(truth) != score_accuracy(predicted, truth):
        raise AssertionError(f"{sample['file']}: found/known disagrees with score_accuracy")
    return {
        "file": sample["file"],
        "width": width,
        "height": height,
        "ratio_pad": [list(ratio_pad[0]), list(ratio_pad[1])],
        "pads": letterbox_pads(width, height),
        "columns": columns,
        "detections": [_detection_json(d) for d in detections],
        "image_score": image_score(detections),
        "found": found,
        "known": len(truth),
    }


def _detection_json(detection: Detection) -> dict[str, Any]:
    return detection.to_json()


def build_fixture(
    samples: list[dict[str, Any]], samples_dir: Path, run: Runner, names: dict[int, str]
) -> list[dict[str, Any]]:
    entries = []
    for sample in samples:
        with Image.open(samples_dir / sample["file"]) as image:
            rgb = np.asarray(image.convert("RGB"))
        tensor, ratio_pad = letterbox(rgb)
        entries.append(build_entry(sample, run(tensor), ratio_pad, names))
    return entries


def write_fixture(path: Path, entries: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries, indent=2, sort_keys=True) + "\n")


def main() -> None:
    torch.set_default_device("cpu")
    samples = json.loads((config.SAMPLES_DIR / SAMPLES_FILE).read_text())
    class_names = detection_config.read(config.DETECTION_CONFIG_PATH).class_names
    names = dict(enumerate(class_names))
    entries = build_fixture(samples, config.SAMPLES_DIR, _phone_runner(), names)
    write_fixture(FIXTURE_PATH, entries)
    print(f"wrote {len(entries)} entries to {FIXTURE_PATH}")


if __name__ == "__main__":
    main()
