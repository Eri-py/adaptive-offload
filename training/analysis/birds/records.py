"""Stored bird predictions: the read path and the two-model alignment the budget experiment uses.

Restored from the removed `training/birds/` (`config`, `evaluation/records`, `store`, `summary`)
for the A8 figures. Only what `budget_experiment` imports is kept; writing predictions, training
and tracking are gone. The `bird_predictions` rows themselves are still in the shared database.
"""

from pathlib import Path

import pandas as pd
from common.models import BirdPrediction
from sqlalchemy import Engine, select

TRAINING_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = TRAINING_DIR / ".env"  # DATABASE_URL lives here

DATASET_NAME = "cub-200-2011"
# "small" is the phone-sized model, "large" the server-sized one.
MODEL_NAMES = ("small", "large")
CONFIDENCE_MEASURES = ("max_probability", "top2_margin")
_RECORD_COMMAND = (
    "the predictions are recorded by the removed bird code (git 52c0cb4~1), see findings/birds.md"
)


def _numeric_photo_id(photo_id: str) -> int:
    """Integer value of a photo id; "10" must follow "2", which a plain string sort would not."""
    try:
        return int(photo_id)
    except ValueError:
        raise ValueError(
            f"photo id {photo_id!r} is not an integer; stored predictions are ordered "
            "by numeric photo id, which only holds for datasets with integer ids"
        ) from None


def read_predictions(engine: Engine, dataset: str, split: str, model_name: str) -> pd.DataFrame:
    """Stored rows for one (dataset, split, model_name), ordered by numeric photo id."""
    query = select(BirdPrediction).where(
        BirdPrediction.dataset == dataset,
        BirdPrediction.split == split,
        BirdPrediction.model_name == model_name,
    )
    frame = pd.read_sql(query, engine)
    return frame.sort_values(
        "photo_id", key=lambda ids: ids.map(_numeric_photo_id), ignore_index=True
    )


def align_models(small: pd.DataFrame, large: pd.DataFrame) -> pd.DataFrame:
    """One row per photo with `<column>_small`/`<column>_large`, ordered by numeric photo id."""
    if set(small["photo_id"]) != set(large["photo_id"]):
        raise ValueError(
            f"small and large models cover different photos; re-record both. {_RECORD_COMMAND}."
        )
    if small["photo_id"].duplicated().any() or large["photo_id"].duplicated().any():
        raise ValueError("duplicate photo ids in stored predictions")
    joined = small.merge(large, on="photo_id", suffixes=("_small", "_large"))
    return joined.sort_values(
        "photo_id", key=lambda ids: ids.map(_numeric_photo_id), ignore_index=True
    )
