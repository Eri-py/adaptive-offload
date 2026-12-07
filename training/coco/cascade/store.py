"""Persist and read back per-image detection records in the shared `detection_predictions` table."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import pandas as pd
from common.models import DetectionPrediction
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from coco.cascade import config


@dataclass(frozen=True)
class ImageRecord:
    """One model's result on one image."""

    image_id: int
    detections: list[dict[str, Any]]  # `Detection.to_json()` objects
    image_score: float
    accuracy: float
    num_ground_truth: int
    compute_ms: float


def write_records(
    engine: Engine,
    dataset: str,
    split: str,
    model_name: str,
    records: Sequence[ImageRecord],
) -> None:
    """Replace the rows for exactly (dataset, split, model_name) with `records`."""
    with Session(engine) as session:
        session.execute(
            delete(DetectionPrediction).where(
                DetectionPrediction.dataset == dataset,
                DetectionPrediction.split == split,
                DetectionPrediction.model_name == model_name,
            )
        )
        session.add_all(
            DetectionPrediction(
                dataset=dataset,
                image_id=str(record.image_id),
                model_name=model_name,
                split=split,
                detections=record.detections,
                image_score=record.image_score,
                accuracy=record.accuracy,
                num_ground_truth=record.num_ground_truth,
                compute_ms=record.compute_ms,
            )
            for record in records
        )
        session.commit()


def read_records(engine: Engine, split: str) -> pd.DataFrame:
    """One row per image of `split` (for the cascade dataset), ordered by integer `image_id`.

    Columns: `image_id` (int), `split`, `num_ground_truth`, then for each model `<model>` found
    in the table: `<model>_detections` (list of `Detection.to_json()` dicts),
    `<model>_image_score`, `<model>_accuracy` and `<model>_compute_ms`. Images lacking a
    model's row (a half-written run) are dropped, so every returned row has every model.
    """
    query = select(DetectionPrediction).where(
        DetectionPrediction.dataset == config.DATASET_NAME,
        DetectionPrediction.split == split,
    )
    long = pd.read_sql(query, engine)
    long["image_id"] = long["image_id"].astype(int)
    per_model = []
    for model_name, rows in long.groupby("model_name"):
        indexed = rows.set_index("image_id")[
            ["detections", "image_score", "accuracy", "compute_ms"]
        ].add_prefix(f"{model_name}_")
        per_model.append(indexed)
    if not per_model:
        return pd.DataFrame(columns=["image_id", "split", "num_ground_truth"])
    wide = pd.concat(per_model, axis=1, join="inner")
    wide.insert(0, "num_ground_truth", long.groupby("image_id")["num_ground_truth"].first())
    wide.insert(0, "split", split)
    return wide.sort_index().rename_axis("image_id").reset_index()
