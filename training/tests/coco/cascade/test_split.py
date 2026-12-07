from __future__ import annotations

import random

import pytest

from coco.cascade.split import split_images
from coco.datagen.simulate.ground_truth import Box

_BOX = Box("person", 0, 0, 10, 10)


def _ground_truth() -> dict[int, list[Box]]:
    truth = {image_id: [_BOX] for image_id in range(1, 21)}
    truth[100] = []
    return truth


def test_halves_are_disjoint_and_cover_all_labelled_images() -> None:
    validation, test = split_images(_ground_truth(), seed=42)
    assert not set(validation) & set(test)
    assert set(validation) | set(test) == set(range(1, 21))
    assert len(validation) == len(test) == 10


def test_images_without_boxes_are_excluded() -> None:
    validation, test = split_images(_ground_truth(), seed=42)
    assert 100 not in validation + test


def test_split_is_identical_across_calls_and_input_order() -> None:
    truth = _ground_truth()
    reversed_truth = dict(reversed(list(truth.items())))
    assert split_images(truth, 42) == split_images(truth, 42)
    assert split_images(truth, 42) == split_images(reversed_truth, 42)


def test_different_seed_gives_different_split() -> None:
    assert split_images(_ground_truth(), 1) != split_images(_ground_truth(), 2)


def test_overlap_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Rigged:
        def __init__(self, seed: int) -> None: ...

        def shuffle(self, ids: list[int]) -> None:
            ids[:] = [1, 2, 1, 3]

    monkeypatch.setattr(random, "Random", _Rigged)
    with pytest.raises(ValueError, match="overlap"):
        split_images({1: [_BOX], 2: [_BOX], 3: [_BOX], 4: [_BOX]}, seed=0)
