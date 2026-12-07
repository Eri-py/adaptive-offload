from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch

from coco.cascade.config import CONF_THRESHOLD
from coco.cascade.fixtures import (
    build_entry,
    count_matched,
    densify,
    letterbox_pads,
    sparsify,
    write_fixture,
)
from coco.cascade.pipeline import letterbox, postprocess
from coco.datagen.simulate.ground_truth import Box

NAMES = {0: "person", 1: "bicycle"}


def _raw() -> torch.Tensor:
    """(1, 84, 8400) with two strong, overlapping person anchors and one weak anchor."""
    raw = torch.zeros(1, 84, 8400)
    raw[0, :4, 10] = torch.tensor([320.0, 320.0, 100.0, 200.0])
    raw[0, 4, 10] = 0.9
    raw[0, :4, 11] = torch.tensor([322.0, 320.0, 100.0, 200.0])
    raw[0, 4, 11] = 0.8
    raw[0, :4, 500] = torch.tensor([100.0, 100.0, 40.0, 40.0])
    raw[0, 5, 500] = 0.7
    raw[0, 4, 900] = CONF_THRESHOLD  # exactly at the floor: dropped
    return raw


def test_sparsify_keeps_only_columns_above_floor() -> None:
    columns = sparsify(_raw(), CONF_THRESHOLD)

    assert [c["index"] for c in columns] == [10, 11, 500]
    assert all(len(c["values"]) == 84 for c in columns)
    assert columns[0]["values"][:5] == [320.0, 320.0, 100.0, 200.0, torch.tensor(0.9).item()]


def test_densify_round_trips_postprocess() -> None:
    raw = _raw()
    columns = sparsify(raw, CONF_THRESHOLD)
    ratio_pad = ((1.0,), (0.0, 80.0))

    dense = densify(columns, raw.shape)

    assert postprocess(dense, (480, 640), ratio_pad, {**NAMES}) == postprocess(
        raw, (480, 640), ratio_pad, {**NAMES}
    )


def test_letterbox_pads_match_ultralytics() -> None:
    for width, height in ((640, 480), (480, 640), (640, 427), (640, 640), (500, 333)):
        rgb = np.full((height, width, 3), 7, dtype=np.uint8)
        tensor, _ = letterbox(rgb)
        padded = (tensor[0, 0] == 114 / 255).float()
        rows, cols = padded.all(dim=1), padded.all(dim=0)
        pads = letterbox_pads(width, height)
        assert pads["top"] == int(rows.int().cumprod(0).sum())
        assert pads["bottom"] == int(rows.flip(0).int().cumprod(0).sum())
        assert pads["left"] == int(cols.int().cumprod(0).sum())
        assert pads["right"] == int(cols.flip(0).int().cumprod(0).sum())


def test_count_matched() -> None:
    truth = [Box("person", 0, 0, 10, 10), Box("bicycle", 0, 0, 10, 10)]
    predicted = [Box("person", 0, 0, 10, 10), Box("person", 50, 50, 60, 60)]

    assert count_matched(predicted, truth) == 1
    assert count_matched([], []) == 0


def test_entry_shape_and_found_known() -> None:
    sample = {
        "file": "a.jpg",
        "width": 640,
        "height": 480,
        "ground_truth": [{"class_name": "person", "box": [270.0, 140.0, 370.0, 340.0]}],
    }
    entry = build_entry(sample, _raw(), ((1.0,), (0.0, 80.0)), NAMES)

    assert set(entry) == {
        "file", "width", "height", "ratio_pad", "pads", "columns",
        "detections", "image_score", "found", "known",
    }  # fmt: skip
    assert entry["pads"] == {"top": 80, "bottom": 80, "left": 0, "right": 0}
    assert entry["known"] == 1 and entry["found"] == 1
    assert {d["class_name"] for d in entry["detections"]} <= set(NAMES.values())
    assert entry["image_score"] > 0


def test_write_fixture_creates_directory_with_sorted_keys(tmp_path: Path) -> None:
    path = tmp_path / "new" / "dir" / "out.json"

    write_fixture(path, [{"b": 1, "a": 2}])

    assert path.read_text().index('"a"') < path.read_text().index('"b"')
    assert json.loads(path.read_text()) == [{"b": 1, "a": 2}]
