"""Deterministic validation/test split of the COCO images that have ground truth."""

from __future__ import annotations

import random

from coco.datagen.simulate.ground_truth import Box


def split_images(ground_truth: dict[int, list[Box]], seed: int) -> tuple[list[int], list[int]]:
    """Split image ids with at least one ground-truth box into (validation, test) halves.

    Ids are sorted, then shuffled with a seeded generator, so the result depends only
    on the ids and the seed. Raises `ValueError` if the halves overlap.
    """
    ids = sorted(image_id for image_id, boxes in ground_truth.items() if boxes)
    random.Random(seed).shuffle(ids)
    half = len(ids) // 2
    validation_ids, test_ids = ids[:half], ids[half:]
    if set(validation_ids) & set(test_ids):
        raise ValueError("Validation and test splits overlap.")
    return validation_ids, test_ids
