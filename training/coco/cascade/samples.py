"""Bundles a fixed set of test-half photos, with ground truth, for the app's demo.

Only photos whose long side is `config.INPUT_SIZE` and whose EXIF orientation is absent or 1 are
eligible, so on the phone the letterbox only pads (gain 1) and the file can be sent byte for byte.

The pick sees only image ids and the phone's `image_score`, never accuracy: half the photos score
at or above the frozen threshold (the phone would answer) and half below (it would escalate), so
both paths show up without anyone choosing photos that flatter either model.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from common.db import get_engine
from dotenv import load_dotenv
from PIL import Image

from coco.cascade import config, detection_config
from coco.cascade.store import read_records
from coco.datagen.simulate.ground_truth import Box, load_ground_truth

TEST_SPLIT = "test"
SAMPLES_FILE = "samples.json"

_PHONE_SCORE = f"{config.PHONE_MODEL_NAME}_image_score"
_EXIF_ORIENTATION_TAG = 274


def eligible(width: int, height: int, orientation: int | None) -> bool:
    """True if the long side is `config.INPUT_SIZE` and the EXIF orientation is absent or 1."""
    return max(width, height) == config.INPUT_SIZE and orientation in (None, 1)


def select_samples(
    image_ids: Sequence[int],
    phone_scores: Mapping[int, float],
    threshold: float,
    n: int = config.NUM_SAMPLES,
    seed: int = config.SPLIT_SEED,
) -> list[int]:
    """Draw n/2 ids scoring >= `threshold` and n/2 below, returned sorted.

    If one side is short, every id on it is taken and the other side fills the rest (printed).
    """
    ids = sorted(set(image_ids))
    if n > len(ids):
        raise ValueError(f"asked for {n} samples but only {len(ids)} images are available")
    rng = np.random.default_rng(seed)
    above = [i for i in ids if phone_scores[i] >= threshold]
    below = [i for i in ids if phone_scores[i] < threshold]
    want_above = min(n // 2, len(above))
    want_below = min(n - n // 2, len(below))
    if want_above < n // 2:
        want_below = n - want_above
        print(f"only {len(above)} images score >= threshold; filled from below it")
    elif want_below < n - n // 2:
        want_above = n - want_below
        print(f"only {len(below)} images score < threshold; filled from above it")
    chosen = _draw(rng, above, want_above) + _draw(rng, below, want_below)
    return sorted(chosen)


def check_class_names(
    ground_truth: Mapping[int, Sequence[Box]], class_names: Collection[str]
) -> None:
    """Raise ValueError if any ground-truth class is missing from the model vocabulary."""
    known = set(class_names)
    unknown = sorted(
        {box.category_name for boxes in ground_truth.values() for box in boxes} - known
    )
    if unknown:
        raise ValueError(f"ground-truth classes not in detection.json class_names: {unknown}")


def build_entry(
    file: str, image_id: int, width: int, height: int, boxes: Sequence[Box]
) -> dict[str, Any]:
    """One `samples.json` element; boxes are [x1, y1, x2, y2] in original pixels."""
    return {
        "file": file,
        "image_id": image_id,
        "width": width,
        "height": height,
        "ground_truth": [
            {"class_name": b.category_name, "box": [b.x_min, b.y_min, b.x_max, b.y_max]}
            for b in boxes
        ],
    }


def write_samples(out_dir: Path, images_dir: Path, entries: Sequence[dict[str, Any]]) -> None:
    """Copy the JPEGs byte-for-byte, drop stale ones, and write `samples.json`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    keep = {entry["file"] for entry in entries}
    for stale in out_dir.glob("*.jpg"):
        if stale.name not in keep:
            stale.unlink()
    for entry in entries:
        shutil.copyfile(images_dir / entry["file"], out_dir / entry["file"])
    text = json.dumps(list(entries), indent=2, sort_keys=True) + "\n"
    (out_dir / SAMPLES_FILE).write_text(text)


def _draw(rng: np.random.Generator, pool: list[int], k: int) -> list[int]:
    if k == 0:
        return []
    return [int(i) for i in rng.choice(pool, size=k, replace=False)]


def _is_eligible_file(path: Path) -> bool:
    with Image.open(path) as image:
        width, height = image.size
        orientation = image.getexif().get(_EXIF_ORIENTATION_TAG)
    return eligible(width, height, orientation)


def main() -> None:
    load_dotenv(config.COCO_DIR.parents[1] / ".env")
    settings = detection_config.read(config.DETECTION_CONFIG_PATH)
    if settings.cascade is None:
        raise SystemExit(
            "no frozen threshold in detection.json: run python -m coco.cascade.tune first"
        )
    test = read_records(get_engine(), TEST_SPLIT)[["image_id", _PHONE_SCORE]]
    scores = {int(i): float(s) for i, s in zip(test["image_id"], test[_PHONE_SCORE], strict=True)}
    usable = [i for i in scores if _is_eligible_file(config.IMAGES_DIR / f"{i:012d}.jpg")]
    print(f"{len(usable)} of {len(scores)} test images are {config.INPUT_SIZE} px and upright")
    chosen = select_samples(usable, scores, settings.cascade.threshold)

    ground_truth = load_ground_truth(config.ANNOTATIONS_PATH)
    check_class_names({i: ground_truth.get(i, []) for i in chosen}, settings.class_names)
    entries = []
    for image_id in chosen:
        file = f"{image_id:012d}.jpg"
        with Image.open(config.IMAGES_DIR / file) as image:
            width, height = image.size
        entries.append(build_entry(file, image_id, width, height, ground_truth.get(image_id, [])))
    write_samples(config.SAMPLES_DIR, config.IMAGES_DIR, entries)
    print(f"wrote {len(entries)} samples to {config.SAMPLES_DIR}")


if __name__ == "__main__":
    main()
