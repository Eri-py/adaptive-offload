"""Tests for `analysis.birds.records`: the read path and the two-model alignment."""

import pandas as pd
import pytest
from common.models import BirdPrediction
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from analysis.birds.records import align_models, read_predictions

_DATASET = "cub"


def _frame(photo_ids: list[str]) -> pd.DataFrame:
    return pd.DataFrame({"photo_id": photo_ids, "is_correct": [True] * len(photo_ids)})


def _row(photo_id: str, split: str = "val", model: str = "small") -> BirdPrediction:
    return BirdPrediction(
        dataset=_DATASET,
        photo_id=photo_id,
        model_name=model,
        split=split,
        true_label=1,
        predicted_label=1,
        is_correct=True,
        max_probability=0.75,
        top2_margin=0.5,
        training_run_id=None,
    )


def test_read_orders_photo_ids_numerically_and_scopes_to_one_split_and_model(
    postgres_engine: Engine,
) -> None:
    rows = [_row(i) for i in ["10", "2", "100", "1"]]
    rows += [_row("7", split="test"), _row("8", model="large")]
    with Session(postgres_engine) as session:
        session.add_all(rows)
        session.commit()

    frame = read_predictions(postgres_engine, _DATASET, "val", "small")

    assert frame["photo_id"].tolist() == ["1", "2", "10", "100"]
    assert frame["max_probability"].tolist() == [0.75] * 4


def test_non_numeric_photo_id_raises_an_actionable_error(postgres_engine: Engine) -> None:
    with Session(postgres_engine) as session:
        session.add_all([_row("img_7"), _row("1")])
        session.commit()

    with pytest.raises(ValueError, match=r"photo id 'img_7' is not an integer"):
        read_predictions(postgres_engine, _DATASET, "val", "small")


def test_align_models_joins_per_photo_in_numeric_order() -> None:
    joined = align_models(_frame(["10", "2"]), _frame(["2", "10"]))

    assert joined["photo_id"].tolist() == ["2", "10"]
    assert {"is_correct_small", "is_correct_large"} <= set(joined.columns)


def test_mismatched_photo_sets_raise() -> None:
    with pytest.raises(ValueError, match="different photos"):
        align_models(_frame(["1"]), _frame(["2"]))


def test_duplicate_photo_ids_raise() -> None:
    with pytest.raises(ValueError, match="duplicate photo ids"):
        align_models(_frame(["1", "1"]), _frame(["1", "1"]))
