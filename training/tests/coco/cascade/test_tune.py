from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import Engine

from coco.cascade import config
from coco.cascade.evaluate import evaluate
from coco.cascade.store import ImageRecord, write_records
from coco.cascade.tune import Choice, _pick, choose_threshold, load_validation, tracked_metrics


def _frame(rows: list[tuple[float, float, float]]) -> pd.DataFrame:
    """Rows of (phone score, phone accuracy, server accuracy)."""
    return pd.DataFrame(
        rows, columns=["yolov8n_image_score", "yolov8n_accuracy", "yolov8x_accuracy"]
    )


def test_known_answer() -> None:
    # Low-score images are where the phone is bad; the phone is fine on the top three.
    frame = _frame(
        [(0.1, 0.0, 1.0), (0.2, 0.0, 1.0), (0.5, 1.0, 1.0), (0.6, 1.0, 1.0), (0.9, 1.0, 1.0)]
    )

    choice = choose_threshold(frame, tolerance=0.0)

    assert choice.threshold == 0.5
    assert choice.escalation_share == pytest.approx(0.4)
    assert choice.cascade_accuracy == pytest.approx(1.0)
    assert choice.local_accuracy == pytest.approx(0.6)
    assert choice.server_accuracy == pytest.approx(1.0)
    assert choice.n_images == 5
    assert choice.validation_auc == pytest.approx(1.0)


def test_tolerance_allows_fewer_escalations() -> None:
    frame = _frame(
        [(0.1, 0.0, 1.0), (0.2, 0.0, 1.0), (0.5, 1.0, 1.0), (0.6, 1.0, 1.0), (0.9, 1.0, 1.0)]
    )

    choice = choose_threshold(frame, tolerance=0.2)

    assert choice.threshold == 0.2
    assert choice.escalation_share == pytest.approx(0.2)


def test_duplicate_scores_form_one_candidate() -> None:
    frame = _frame([(0.3, 0.0, 1.0), (0.3, 1.0, 1.0), (0.8, 1.0, 1.0)])

    choice = choose_threshold(frame, tolerance=0.0)

    # 0.3 would keep a wrong local answer, so everything below 0.8 must escalate.
    assert choice.threshold == 0.8
    assert choice.escalation_share == pytest.approx(2 / 3)


def test_zero_score_images_always_escalate() -> None:
    # The phone is always within tolerance, yet the no-detection images (score 0) must escalate.
    frame = _frame([(0.0, 1.0, 1.0), (0.0, 1.0, 1.0), (0.4, 1.0, 1.0), (0.9, 1.0, 1.0)])

    choice = choose_threshold(frame, tolerance=0.0)

    assert choice.threshold > 0
    assert choice.escalation_share >= 0.5


def test_all_zero_scores_escalate_everything() -> None:
    choice = choose_threshold(_frame([(0.0, 1.0, 1.0), (0.0, 1.0, 1.0)]), tolerance=0.0)

    assert choice.threshold > 0
    assert choice.escalation_share == 1.0


def test_evaluate_agrees_with_the_tuner() -> None:
    frame = _frame(
        [(0.0, 0.0, 1.0), (0.1, 0.0, 1.0), (0.2, 0.5, 1.0), (0.5, 1.0, 1.0), (0.9, 1.0, 0.5)]
    )
    frame.insert(0, "image_id", range(len(frame)))

    choice = choose_threshold(frame, tolerance=0.0)

    assert evaluate(frame, choice.threshold).cascade.mean == pytest.approx(choice.cascade_accuracy)


def test_ties_go_to_the_higher_threshold() -> None:
    thresholds = np.array([0.2, 0.4, 0.6])
    shares = np.array([0.5, 0.5, 0.9])

    assert _pick(thresholds, shares, np.array([True, True, True])) == 1
    assert _pick(thresholds, shares, np.array([True, False, True])) == 0


def test_escalate_everything_always_qualifies() -> None:
    # The phone is always wrong, so only escalating everything matches the server.
    frame = _frame([(0.1, 0.0, 1.0), (0.5, 0.0, 1.0), (0.9, 0.0, 1.0)])

    choice = choose_threshold(frame, tolerance=0.0)

    assert choice.threshold > 0.9
    assert choice.escalation_share == 1.0
    assert choice.cascade_accuracy == pytest.approx(1.0)
    # Every score ranks the same single class, so the AUC is undefined rather than a crash.
    assert choice.validation_auc is None


def test_threshold_reproduces_the_chosen_escalation_set() -> None:
    frame = _frame([(0.1, 0.0, 1.0), (0.5, 0.0, 1.0), (0.9, 0.0, 1.0)])

    choice = choose_threshold(frame, tolerance=0.0)

    escalated = (frame["yolov8n_image_score"] < choice.threshold).mean()
    assert escalated == choice.escalation_share


def test_empty_validation_is_rejected() -> None:
    with pytest.raises(ValueError):
        choose_threshold(_frame([]), tolerance=0.0)


def _record(image_id: int, score: float, accuracy: float) -> ImageRecord:
    return ImageRecord(image_id, [], score, accuracy, 1, 1.0)


def _write(engine: Engine, split: str, phone: list[ImageRecord], server: list[ImageRecord]) -> None:
    write_records(engine, config.DATASET_NAME, split, config.PHONE_MODEL_NAME, phone)
    write_records(engine, config.DATASET_NAME, split, config.SERVER_MODEL_NAME, server)


def test_loader_ignores_perturbed_test_rows(postgres_engine: Engine) -> None:
    server = [_record(1, 0.9, 1.0), _record(2, 0.9, 1.0), _record(3, 0.9, 1.0)]
    phone = [_record(1, 0.1, 0.0), _record(2, 0.5, 1.0), _record(3, 0.9, 1.0)]
    _write(postgres_engine, "validation", phone, server)
    _write(postgres_engine, "test", [_record(10, 0.1, 1.0)], [_record(10, 0.9, 1.0)])
    before = choose_threshold(load_validation(postgres_engine), config.ACCURACY_TOLERANCE)

    _write(
        postgres_engine,
        "test",
        [_record(10, 0.95, 0.0), _record(11, 0.01, 1.0)],
        [_record(10, 0.2, 0.0), _record(11, 0.3, 1.0)],
    )
    after = choose_threshold(load_validation(postgres_engine), config.ACCURACY_TOLERANCE)

    assert after == before
    assert after.n_images == 3


def test_tracked_metrics_carry_every_choice_field() -> None:
    choice = Choice(0.5, 0.4, 0.9, 0.6, 0.95, 0.7, 10)

    assert tracked_metrics(choice) == {
        "validation_threshold": 0.5,
        "validation_escalation_share": 0.4,
        "validation_accuracy_local": 0.6,
        "validation_accuracy_server": 0.95,
        "validation_accuracy_cascade": 0.9,
        "validation_auc": 0.7,
    }


def test_tracked_metrics_omit_an_undefined_auc() -> None:
    choice = Choice(0.5, 0.4, 0.9, 0.6, 0.95, None, 10)

    assert "validation_auc" not in tracked_metrics(choice)
