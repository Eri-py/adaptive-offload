"""Tests for `analysis.live.metrics` against hand-built frames with worked-out answers."""

from typing import Any

import numpy as np
import pandas as pd
import pytest

from analysis.live.metrics import (
    ALL_PATHS,
    OVERALL,
    bootstrap_ci,
    calibration_accuracy,
    compute_metrics,
    latency,
    split_calibration,
)

RESAMPLES = 300


def _scan(condition: str, path: str, reason: str, **fields: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "condition": condition,
        "path": path,
        "reason": reason,
        "photo_source": "sample",
        "payload_bytes": 1000,
        "budget_ms": 300.0,
        "budget_met": True,
        "phone_ms": 30.0,
        "phone_prepare_ms": 8.0,
        "phone_decode_ms": 10.0,
        "phone_model_ms": 15.0,
        "phone_postprocess_ms": 5.0,
        "total_wait_ms": 100.0,
        "predicted_round_trip_ms": None,
        "server_round_trip_ms": None,
        "server_compute_ms": None,
        "phone_found": None,
        "server_found": None,
        "known_objects": None,
    }
    row.update(fields)
    return row


def _frame() -> pd.DataFrame:
    return pd.DataFrame(
        [
            _scan(
                "wifi",
                "phone",
                "confident",
                total_wait_ms=50.0,
                phone_found=3,
                server_found=4,
                known_objects=5,
                server_compute_ms=20.0,
                server_round_trip_ms=100.0,
                predicted_round_trip_ms=90.0,
                payload_bytes=1000,
                budget_ms=200.0,
            ),
            _scan(
                "wifi",
                "server",
                "fits",
                total_wait_ms=300.0,
                phone_found=2,
                server_found=4,
                known_objects=5,
                server_compute_ms=40.0,
                server_round_trip_ms=200.0,
                predicted_round_trip_ms=150.0,
                payload_bytes=2000,
                budget_ms=400.0,
            ),
            _scan(
                "wifi",
                "phone_kept",
                "over_budget",
                total_wait_ms=400.0,
                phone_found=3,
                server_found=5,
                known_objects=5,
                server_compute_ms=30.0,
                server_round_trip_ms=140.0,
                predicted_round_trip_ms=100.0,
                payload_bytes=1500,
                budget_met=False,
            ),
            _scan(
                "wifi",
                "phone_kept",
                "server_failed",
                total_wait_ms=80.0,
                photo_source="camera",
                budget_ms=None,
                phone_ms=100.0,
            ),
            _scan(
                "lte",
                "server",
                "no_budget",
                total_wait_ms=600.0,
                phone_found=1,
                server_found=2,
                known_objects=4,
                server_compute_ms=50.0,
                server_round_trip_ms=500.0,
                payload_bytes=500,
                budget_ms=None,
            ),
            _scan(
                "lte",
                "phone_kept",
                "no_estimate",
                total_wait_ms=90.0,
                phone_found=2,
                server_found=2,
                known_objects=4,
                budget_ms=None,
            ),
        ]
    )


def test_path_split_counts_shares_and_kept_reasons() -> None:
    split = compute_metrics(_frame(), resamples=RESAMPLES).path_split

    overall = split[OVERALL]
    assert overall is not None
    assert overall.n == 6
    assert overall.counts == {"phone": 1, "server": 2, "phone_kept": 3}
    assert overall.shares["server"] == pytest.approx(2 / 6)
    assert overall.kept_by_reason == {"over_budget": 1, "no_estimate": 1, "server_failed": 1}

    wifi = split["wifi"]
    assert wifi is not None
    assert wifi.n == 4
    assert wifi.counts == {"phone": 1, "server": 1, "phone_kept": 2}
    assert wifi.kept_by_reason == {"over_budget": 1, "no_estimate": 0, "server_failed": 1}

    lte = split["lte"]
    assert lte is not None
    assert lte.counts == {"phone": 0, "server": 1, "phone_kept": 1}


def test_latency_waits_budget_stages_and_decomposition() -> None:
    result = latency(_frame(), resamples=RESAMPLES)

    wifi = result["wifi"][ALL_PATHS]
    assert wifi is not None
    assert wifi.n == 4
    assert wifi.median_wait_ms == pytest.approx(190.0)  # waits 50, 80, 300, 400
    assert wifi.p90_wait_ms == pytest.approx(370.0)
    assert sorted(wifi.waits_ms) == [50.0, 80.0, 300.0, 400.0]
    assert wifi.budget_n == 3  # the camera scan has no budget
    assert wifi.budget_met_share == pytest.approx(2 / 3)
    assert wifi.stage_median_ms == {
        "prepare": 8.0,
        "decode": 10.0,
        "model": 15.0,
        "postprocess": 5.0,
    }
    assert wifi.decomposition_failures == 1  # phone_ms 100 against stages summing to 30

    lte = result["lte"][ALL_PATHS]
    assert lte is not None
    assert lte.decomposition_failures == 0
    assert lte.budget_n == 0
    assert lte.budget_met_share is None
    assert lte.budget_met_ci is None

    server = result["wifi"]["server"]
    assert server is not None
    assert server.median_wait_ms == 300.0


def test_latency_group_without_scans_is_none() -> None:
    assert latency(_frame(), resamples=RESAMPLES)["lte"]["phone"] is None


def test_accuracy_cost_uses_server_final_only_for_server_path() -> None:
    cost = compute_metrics(_frame(), resamples=RESAMPLES).accuracy_cost

    overall = cost[OVERALL]
    assert overall is not None
    # Scans with ground truth: wifi 1-3 and lte 1-2; the camera scan is excluded.
    assert overall.n == 5
    assert (overall.phone_found, overall.server_found, overall.known_objects) == (11, 17, 23)
    assert overall.final_found == 14  # 3 + 4 + 3 + 2 + 2
    assert overall.accuracy_given_up == pytest.approx(3 / 23)

    wifi = cost["wifi"]
    assert wifi is not None
    assert (wifi.phone_found, wifi.server_found, wifi.known_objects) == (8, 13, 15)
    assert wifi.accuracy_given_up == pytest.approx(0.2)

    lte = cost["lte"]
    assert lte is not None
    assert lte.accuracy_given_up == 0.0


def test_accuracy_cost_counts_samples_without_the_other_path() -> None:
    df = _frame()
    toggle_off = _scan("wifi", "phone", "confident", phone_found=2, known_objects=5)
    df = pd.concat([df, pd.DataFrame([toggle_off])], ignore_index=True)

    cost = compute_metrics(df, resamples=RESAMPLES).accuracy_cost

    wifi, lte, overall = cost["wifi"], cost["lte"], cost[OVERALL]
    assert wifi is not None and lte is not None and overall is not None
    assert wifi.without_other_path == 1  # the failed-server camera scan is not one
    assert lte.without_other_path == 0
    assert overall.without_other_path == 1
    assert overall.n == 5  # the toggle-off scan is not usable


def test_accuracy_cost_without_ground_truth_is_none() -> None:
    df = pd.DataFrame([_scan("wifi", "phone", "confident", photo_source="camera")])
    assert compute_metrics(df, resamples=RESAMPLES).accuracy_cost["wifi"] is None


def test_compute_saved() -> None:
    saved = compute_metrics(_frame(), resamples=RESAMPLES).compute_saved

    overall = saved[OVERALL]
    assert overall is not None
    # Avoided: the phone scan, over_budget and no_estimate; server_failed did call.
    assert overall.avoided_calls == 3
    assert overall.avoided_share == pytest.approx(3 / 6)
    assert overall.median_server_compute_ms == 35.0  # 20, 30, 40, 50
    assert overall.compute_n == 4
    assert overall.gpu_saved_ms == 105.0
    assert overall.uploads_saved_bytes == 3500  # 1000 + 1500 + 1000

    # Every row uses the session median.
    wifi = saved["wifi"]
    assert wifi is not None
    assert wifi.median_server_compute_ms == 35.0
    assert wifi.avoided_calls == 2
    assert wifi.avoided_share == pytest.approx(0.5)
    assert wifi.gpu_saved_ms == 70.0

    lte = saved["lte"]
    assert lte is not None
    assert lte.avoided_calls == 1
    assert lte.gpu_saved_ms == 35.0
    assert lte.uploads_saved_bytes == 1000


def test_compute_saved_uses_session_median_for_a_condition_without_compute() -> None:
    df = pd.DataFrame(
        [
            _scan("wifi", "server", "fits", server_compute_ms=40.0),
            _scan("lte", "phone", "confident"),
        ]
    )
    lte = compute_metrics(df, resamples=RESAMPLES).compute_saved["lte"]
    assert lte is not None
    assert lte.median_server_compute_ms == 40.0
    assert lte.compute_n == 1
    assert lte.gpu_saved_ms == 40.0


def test_compute_saved_without_server_compute_has_no_gpu_figure() -> None:
    df = pd.DataFrame([_scan("wifi", "phone", "confident")])
    saved = compute_metrics(df, resamples=RESAMPLES).compute_saved["wifi"]
    assert saved is not None
    assert saved.avoided_calls == 1
    assert saved.gpu_saved_ms is None


def test_prediction_error() -> None:
    error = compute_metrics(_frame(), resamples=RESAMPLES).prediction_error

    overall = error[OVERALL]
    assert overall.n == 3  # errors 10, 50, 40
    assert overall.median_ms == 40.0
    assert overall.mean_abs_ms == pytest.approx(100 / 3)
    assert overall.p90_abs_ms == pytest.approx(48.0)
    assert overall.reached_server_without_prediction == 1

    assert error["wifi"].n == 3
    assert error["wifi"].reached_server_without_prediction == 0

    lte = error["lte"]
    assert lte.n == 0
    assert lte.median_ms is None
    assert lte.median_ci is None
    assert lte.reached_server_without_prediction == 1


def test_bootstrap_is_deterministic_and_contains_the_estimate() -> None:
    values = np.array([10.0, 12.0, 9.0, 15.0, 11.0, 14.0, 10.0, 13.0])

    first = bootstrap_ci(values, lambda v: float(np.median(v)), resamples=500)
    second = bootstrap_ci(values, lambda v: float(np.median(v)), resamples=500)

    assert first is not None
    assert first == second
    assert first.low <= float(np.median(values)) <= first.high
    other_seed = bootstrap_ci(values, lambda v: float(np.median(v)), seed=1, resamples=500)
    assert other_seed is not None


def test_bootstrap_of_nothing_is_none() -> None:
    assert bootstrap_ci(np.array([]), lambda v: 0.0) is None


def test_metric_intervals_contain_their_estimates() -> None:
    metrics = compute_metrics(_frame(), resamples=RESAMPLES)

    saved = metrics.compute_saved[OVERALL]
    assert saved is not None and saved.avoided_share_ci is not None
    assert saved.avoided_share_ci.low <= saved.avoided_share <= saved.avoided_share_ci.high

    cost = metrics.accuracy_cost[OVERALL]
    assert cost is not None and cost.accuracy_given_up_ci is not None
    assert cost.accuracy_given_up is not None
    assert cost.accuracy_given_up_ci.low <= cost.accuracy_given_up <= cost.accuracy_given_up_ci.high

    stats = metrics.latency[OVERALL][ALL_PATHS]
    assert stats is not None and stats.budget_met_ci is not None
    assert stats.budget_met_share is not None
    assert stats.budget_met_ci.low <= stats.budget_met_share <= stats.budget_met_ci.high

    error = metrics.prediction_error[OVERALL]
    assert error.median_ci is not None and error.median_ms is not None
    assert error.median_ci.low <= error.median_ms <= error.median_ci.high


def test_listed_conditions_give_empty_windows_a_row_in_file_order() -> None:
    df = _frame()
    df = df[df["condition"] == "lte"]

    metrics = compute_metrics(df, resamples=RESAMPLES, conditions=["wifi", "lte", "5g"])

    assert metrics.conditions == ("wifi", "lte", "5g")
    assert metrics.path_split["wifi"] is None
    assert metrics.latency["5g"][ALL_PATHS] is None
    assert metrics.accuracy_cost["wifi"] is None
    assert metrics.compute_saved["5g"] is None
    assert metrics.prediction_error["wifi"].n == 0


def test_intervals_are_the_same_for_the_same_rows_once_sorted() -> None:
    df = _frame().assign(order=range(6))
    shuffled = df.sample(frac=1, random_state=3)

    first = compute_metrics(df, resamples=RESAMPLES).compute_saved[OVERALL]
    second = compute_metrics(shuffled.sort_values("order"), resamples=RESAMPLES).compute_saved[
        OVERALL
    ]

    assert first == second


def _calibration(**fields: Any) -> dict[str, Any]:
    return _scan("wifi", "phone", "confident", photo_source="calibration", **fields)


def test_split_calibration_separates_the_rows() -> None:
    frame = pd.DataFrame([_scan("wifi", "phone", "confident"), _calibration(), _calibration()])

    calibration, rest = split_calibration(frame)

    assert len(calibration) == 2
    assert len(rest) == 1
    assert (rest["photo_source"] == "sample").all()


def test_calibration_accuracy_counts_usable_rows_with_an_interval() -> None:
    frame = pd.DataFrame(
        [
            _calibration(phone_found=1, server_found=3, known_objects=4),
            _calibration(phone_found=2, server_found=2, known_objects=4),
            _calibration(phone_found=1, server_found=None, known_objects=3),  # no server run
            _calibration(phone_found=0, server_found=0, known_objects=0),  # nothing known
        ]
    )

    result = calibration_accuracy(frame, resamples=RESAMPLES)

    assert result is not None
    assert (result.n, result.known_objects) == (2, 8)
    assert (result.phone_found, result.server_found) == (3, 5)
    assert result.phone_share == pytest.approx(3 / 8)
    assert result.server_share == pytest.approx(5 / 8)
    assert result.phone_share_ci is not None
    assert result.phone_share_ci.low <= 3 / 8 <= result.phone_share_ci.high
    assert result.server_share_ci is not None
    assert result.server_share_ci.low <= 5 / 8 <= result.server_share_ci.high


def test_calibration_accuracy_without_usable_rows_is_none() -> None:
    empty, _ = split_calibration(pd.DataFrame([_scan("wifi", "phone", "confident")]))
    unusable = pd.DataFrame([_calibration(phone_found=1, known_objects=3)])

    assert calibration_accuracy(empty) is None
    assert calibration_accuracy(unusable) is None
