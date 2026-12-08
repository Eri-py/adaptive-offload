"""Tests for the server cost curve computation."""

import numpy as np
import pandas as pd
import pytest

from analysis.cost.curve import SCANS_PER_UNIT, TOLERANCES, CostCurve, compute_curve
from analysis.replay.replay import UsableScans
from coco.cascade.evaluate import evaluate
from coco.cascade.tune import choose_threshold

RESAMPLES = 50
GFLOPS = {"yolov8n": 8.7, "yolov8x": 257.8}


def records(count: int, seed: int) -> pd.DataFrame:
    """Phone score tracks phone accuracy, so higher thresholds trade accuracy for calls."""
    rng = np.random.default_rng(seed)
    score = rng.uniform(0.05, 1.0, count)
    return pd.DataFrame(
        {
            "image_id": np.arange(count),
            "yolov8n_image_score": score,
            "yolov8n_accuracy": np.clip(score + rng.normal(0, 0.2, count), 0, 1),
            "yolov8x_accuracy": np.clip(0.9 + rng.normal(0, 0.1, count), 0, 1),
        }
    )


def calibration() -> UsableScans:
    # Score 0.0 always escalates and 1.5 never does, whatever the thresholds are.
    frame = pd.DataFrame(
        {
            "image_score": [0.0, 0.0, 1.5, 1.5],
            "phone_found": [1.0, 2.0, 3.0, 1.0],
            "server_found": [4.0, 5.0, 4.0, 4.0],
            "known_objects": [5.0, 5.0, 5.0, 5.0],
        }
    )
    return UsableScans(frame, left_out=3)


def curve(shipped_threshold: float | None = None) -> CostCurve:
    """The curve; the shipped threshold defaults to the tuned one for the shipped tolerance."""
    validation = records(400, 1)
    if shipped_threshold is None:
        shipped_threshold = choose_threshold(validation, TOLERANCES[0]).threshold
    return compute_curve(
        validation, records(300, 2), calibration(), GFLOPS, shipped_threshold, RESAMPLES
    )


def test_one_row_per_tolerance_in_order() -> None:
    assert tuple(row.tolerance for row in curve().rows) == TOLERANCES


def test_thresholds_equal_the_shipped_tuning_rule() -> None:
    validation = records(400, 1)
    for row in curve().rows:
        assert row.threshold == choose_threshold(validation, row.tolerance).threshold


def test_test_figures_match_the_existing_evaluation() -> None:
    test = records(300, 2)
    for row in curve().rows:
        report = evaluate(test, row.threshold)
        assert row.calls_avoided_share == report.calls_avoided_share
        assert row.given_up == report.given_up


def test_random_baseline_is_share_times_the_test_gap() -> None:
    result = curve()
    gap = result.server_accuracy - result.local_accuracy
    for row in result.rows:
        assert row.random_given_up == pytest.approx(row.calls_avoided_share * gap)


def test_gflops_avoided_per_1000_scans() -> None:
    for row in curve().rows:
        assert row.gflops_avoided == pytest.approx(
            row.calls_avoided_share * SCANS_PER_UNIT * GFLOPS["yolov8x"]
        )
    assert curve().phone_gflops == GFLOPS["yolov8n"]
    assert curve().server_gflops == GFLOPS["yolov8x"]


def test_calibration_shares_on_a_small_frame() -> None:
    result = curve()
    for row in result.rows:
        assert row.phone_escalated == 0.5
        # Escalated scans credit the server (4 + 5), the rest the phone (3 + 1), of 20 known.
        assert row.phone_found == pytest.approx(13 / 20)
        assert row.phone_found_ci is not None
        assert row.phone_found_ci.low <= row.phone_found <= row.phone_found_ci.high
    assert result.always_server_found == pytest.approx(17 / 20)
    assert result.calibration_scans == 4
    assert result.calibration_left_out == 3


def test_baselines_come_from_the_test_records() -> None:
    test = records(300, 2)
    result = curve()
    report = evaluate(test, result.rows[0].threshold)
    assert result.local_accuracy == report.local.mean
    assert result.server_accuracy == report.server.mean
    assert result.test_images == 300


def test_two_computations_are_identical() -> None:
    assert curve() == curve()
