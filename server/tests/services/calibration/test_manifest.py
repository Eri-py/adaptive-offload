import json
from pathlib import Path

import pytest

from api.services.calibration.manifest import (
    CalibrationUnavailableError,
    load_manifest,
    read_image_bytes,
)

MANIFEST = {
    "split_seed": 7,
    "images": [
        {
            "file": "a.jpg",
            "image_id": 1,
            "width": 4,
            "height": 3,
            "ground_truth": [{"class_name": "cat", "box": [0, 0, 2, 2]}],
        }
    ],
}


def test_load_manifest_parses_entries(tmp_path: Path) -> None:
    path = tmp_path / "m.json"
    path.write_text(json.dumps(MANIFEST))

    manifest = load_manifest(path)

    assert manifest.split_seed == 7
    assert manifest.images[0].ground_truth[0].class_name == "cat"


def test_missing_manifest_names_path_and_command(tmp_path: Path) -> None:
    path = tmp_path / "absent.json"

    with pytest.raises(CalibrationUnavailableError) as error:
        load_manifest(path)

    assert str(path) in str(error.value)
    assert "coco.cascade.calibration_manifest" in str(error.value)


def test_failed_load_is_not_cached(tmp_path: Path) -> None:
    path = tmp_path / "late.json"
    with pytest.raises(CalibrationUnavailableError):
        load_manifest(path)

    path.write_text(json.dumps(MANIFEST))

    assert len(load_manifest(path).images) == 1


def test_read_image_bytes_missing_file(tmp_path: Path) -> None:
    with pytest.raises(CalibrationUnavailableError, match="missing"):
        read_image_bytes(tmp_path, "nope.jpg")
