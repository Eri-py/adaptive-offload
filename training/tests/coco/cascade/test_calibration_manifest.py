from __future__ import annotations

from pathlib import Path

from PIL import Image

from coco.cascade.calibration_manifest import build_manifest
from coco.cascade.split import split_images
from coco.datagen.simulate.ground_truth import Box

SEED = 42


def _ground_truth() -> dict[int, list[Box]]:
    box = Box(category_name="cat", x_min=1.0, y_min=2.0, x_max=30.0, y_max=40.0)
    return {i: [box] for i in range(1, 41)}


def _write_images(images_dir: Path, ids: list[int]) -> None:
    for image_id in ids:
        Image.new("RGB", (64, 48)).save(images_dir / f"{image_id:012d}.jpg")


def _always(_: Path) -> bool:
    return True


def test_only_test_ids_in_split_order(tmp_path: Path) -> None:
    ground_truth = _ground_truth()
    validation, test = split_images(ground_truth, SEED)
    _write_images(tmp_path, validation + test)

    manifest = build_manifest(ground_truth, SEED, _always, tmp_path)

    assert manifest["split_seed"] == SEED
    assert [e["image_id"] for e in manifest["images"]] == test
    assert not {e["image_id"] for e in manifest["images"]} & set(validation)
    first = manifest["images"][0]
    assert (first["width"], first["height"]) == (64, 48)
    assert first["ground_truth"] == [{"class_name": "cat", "box": [1.0, 2.0, 30.0, 40.0]}]


def test_ineligible_files_dropped(tmp_path: Path) -> None:
    ground_truth = _ground_truth()
    _, test = split_images(ground_truth, SEED)
    _write_images(tmp_path, test)
    dropped = {test[0], test[3]}

    manifest = build_manifest(ground_truth, SEED, lambda p: int(p.stem) not in dropped, tmp_path)

    assert [e["image_id"] for e in manifest["images"]] == [i for i in test if i not in dropped]


def test_two_runs_identical(tmp_path: Path) -> None:
    ground_truth = _ground_truth()
    _write_images(tmp_path, list(ground_truth))

    assert build_manifest(ground_truth, SEED, _always, tmp_path) == build_manifest(
        ground_truth, SEED, _always, tmp_path
    )
