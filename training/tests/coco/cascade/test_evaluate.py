from __future__ import annotations

import inspect

import pandas as pd
import pytest

from coco.cascade import evaluate as evaluate_module
from coco.cascade.evaluate import evaluate


def _frame() -> pd.DataFrame:
    # (score, phone accuracy, server accuracy); threshold 0.5 escalates the first two rows.
    rows = [
        (0.1, 0.0, 1.0),
        (0.2, 0.5, 1.0),
        (0.5, 1.0, 1.0),
        (0.9, 1.0, 0.5),
    ]
    frame = pd.DataFrame(
        rows, columns=["yolov8n_image_score", "yolov8n_accuracy", "yolov8x_accuracy"]
    )
    frame.insert(0, "image_id", [1, 2, 3, 4])
    return frame


def test_policy_math_on_hand_built_frame() -> None:
    report = evaluate(_frame(), threshold=0.5)

    assert report.n_images == 4
    assert report.local.mean == pytest.approx(0.625)
    assert report.server.mean == pytest.approx(0.875)
    # Cascade takes server on rows 1-2 and phone on rows 3-4: (1 + 1 + 1 + 1) / 4.
    assert report.cascade.mean == pytest.approx(1.0)
    assert report.given_up.mean == pytest.approx(-0.125)
    assert report.escalated == 2
    assert report.escalation_share == pytest.approx(0.5)
    assert report.calls_avoided == 2
    assert report.calls_avoided_share == pytest.approx(0.5)
    for interval in (report.local, report.server, report.cascade, report.given_up):
        assert interval.ci_low <= interval.mean <= interval.ci_high


def test_cascade_test_carries_report_figures() -> None:
    report = evaluate(_frame(), threshold=0.5)
    test = evaluate_module.cascade_test(report)
    assert test.accuracy_given_up == report.given_up.mean
    assert (test.ci_low, test.ci_high) == (report.given_up.ci_low, report.given_up.ci_high)
    assert test.calls_avoided_share == pytest.approx(0.5)
    assert test.n_images == 4


def test_threshold_extremes() -> None:
    everything = evaluate(_frame(), threshold=2.0)
    nothing = evaluate(_frame(), threshold=0.1)  # smallest score: nothing is below it

    assert everything.escalation_share == 1.0
    assert everything.cascade.mean == pytest.approx(everything.server.mean)
    assert everything.given_up.mean == pytest.approx(0.0)
    assert nothing.calls_avoided == 4
    assert nothing.cascade.mean == pytest.approx(nothing.local.mean)


def test_non_positive_threshold_is_rejected() -> None:
    with pytest.raises(ValueError, match="must be > 0"):
        evaluate(_frame(), threshold=0.0)


def test_repeated_calls_are_identical() -> None:
    assert evaluate(_frame(), 0.5) == evaluate(_frame(), 0.5)


def test_empty_test_split_is_rejected() -> None:
    with pytest.raises(ValueError, match="no test records"):
        evaluate(_frame().iloc[0:0], 0.5)


def test_main_takes_no_threshold() -> None:
    assert not inspect.signature(evaluate_module.main).parameters
    assert "argparse" not in inspect.getsource(evaluate_module)
