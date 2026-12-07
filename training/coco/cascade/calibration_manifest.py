"""Lists every eligible test-half photo with ground truth, for the latency-calibration run.

Unlike `samples.py` (24 hand-bundled demo photos) this keeps all test-split photos that pass the
same 640-px upright check, in `split_images` test order, so a run is reproducible.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image

from coco.cascade import config
from coco.cascade.samples import _is_eligible_file, build_entry
from coco.cascade.split import split_images
from coco.datagen.simulate.ground_truth import Box, load_ground_truth

MANIFEST_PATH = config.COCO_DIR / "calibration-manifest.json"


def build_manifest(
    ground_truth: dict[int, list[Box]],
    seed: int,
    is_eligible: Callable[[Path], bool],
    images_dir: Path = config.IMAGES_DIR,
) -> dict[str, Any]:
    """Manifest of the test-split images whose file passes `is_eligible`, in test order."""
    _, test_ids = split_images(ground_truth, seed)
    images = []
    for image_id in test_ids:
        file = f"{image_id:012d}.jpg"
        if not is_eligible(images_dir / file):
            continue
        with Image.open(images_dir / file) as image:
            width, height = image.size
        images.append(build_entry(file, image_id, width, height, ground_truth[image_id]))
    return {"split_seed": seed, "images": images}


def main() -> None:
    ground_truth = load_ground_truth(config.ANNOTATIONS_PATH)
    manifest = build_manifest(ground_truth, config.SPLIT_SEED, _is_eligible_file)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"wrote {len(manifest['images'])} images to {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
