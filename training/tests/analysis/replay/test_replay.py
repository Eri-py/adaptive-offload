"""Tests for the cascade replay computation."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from analysis.latency.fit import FIT_FRACTION, MIN_SCANS, TooFewScansError
from analysis.replay.replay import (
    BUDGETS_MS,
    SKIPPED_REASON,
    LoadedModel,
    RoundTripModel,
    always_phone,
    always_server,
    compute_replay,
    decide_escalations,
    filter_usable,
    held_out,
    load_model,
    predict_round_trip,
    replay_budget,
)

RESAMPLES = 50


def _scan(**overrides: float | None) -> dict[str, float | None]:
    row: dict[str, float | None] = {
        "image_score": 0.2,
        "threshold": 0.5,
        "phone_ms": 100.0,
        "predicted_round_trip_ms": 200.0,
        "server_round_trip_ms": 250.0,
        "phone_found": 1.0,
        "server_found": 3.0,
        "known_objects": 4.0,
        "ping_ms": 50.0,
        "payload_bytes": 100_000.0,
        "idle_ms": 2_000.0,
    }
    row.update(overrides)
    return row


def _frame(rows: list[dict[str, float | None]]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def _padded(rows: list[dict[str, float | None]]) -> pd.DataFrame:
    """`rows` followed by enough default scans to pass the minimum."""
    return _frame(rows + [_scan() for _ in range(MIN_SCANS)])


def _many(count: int = 50) -> pd.DataFrame:
    rng = np.random.default_rng(3)
    return _frame(
        [
            _scan(
                image_score=float(rng.uniform(0, 1)),
                phone_ms=float(rng.uniform(60, 200)),
                predicted_round_trip_ms=float(rng.uniform(100, 400)),
                server_round_trip_ms=float(rng.uniform(100, 500)),
                phone_found=float(rng.integers(0, 3)),
                server_found=float(rng.integers(2, 5)),
            )
            for _ in range(count)
        ]
    )


class TestFilterUsable:
    @pytest.mark.parametrize(
        "bad",
        [
            {"server_round_trip_ms": None},
            {"phone_found": None},
            {"server_found": None},
            {"known_objects": 0.0},
            {"known_objects": None},
        ],
    )
    def test_each_left_out_reason_is_counted(self, bad: dict[str, float | None]) -> None:
        usable = filter_usable(_padded([_scan(**bad)]))
        assert usable.left_out == 1
        assert len(usable.frame) == MIN_SCANS

    def test_keeps_all_good_scans(self) -> None:
        usable = filter_usable(_frame([_scan() for _ in range(MIN_SCANS)]))
        assert usable.left_out == 0

    def test_refuses_under_minimum_with_count(self) -> None:
        frame = _frame([_scan() for _ in range(MIN_SCANS - 1)] + [_scan(known_objects=0.0)])
        with pytest.raises(TooFewScansError) as error:
            filter_usable(frame)
        assert error.value.count == MIN_SCANS - 1


class TestRule:
    def test_confident_scan_stays_on_phone_under_every_budget(self) -> None:
        frame = _frame([_scan(image_score=0.9, threshold=0.5)])
        for budget in BUDGETS_MS:
            result = replay_budget(frame, budget, resamples=RESAMPLES)
            assert result.offload == 0.0
            assert result.median_wait_ms == 100.0
            assert result.found == 1 / 4

    def test_score_equal_to_threshold_is_confident(self) -> None:
        frame = _frame([_scan(image_score=0.5, threshold=0.5)])
        assert not decide_escalations(frame, None)[0]

    def test_unsure_scan_without_budget_goes_to_server(self) -> None:
        result = replay_budget(_frame([_scan()]), None, resamples=RESAMPLES)
        assert result.offload == 1.0
        assert result.median_wait_ms == 350.0
        assert result.found == 3 / 4
        assert result.met is None
        assert result.met_ci is None

    def test_fits_boundary_including_equality(self) -> None:
        # phone 100 + predicted 200 = 300: exactly the budget fits, 1 ms less does not.
        frame = _frame([_scan()])
        assert decide_escalations(frame, 300)[0]
        assert not decide_escalations(frame, 299)[0]

    def test_over_budget_keeps_phone_answer_and_wait(self) -> None:
        result = replay_budget(_frame([_scan()]), 250, resamples=RESAMPLES)
        assert result.offload == 0.0
        assert result.median_wait_ms == 100.0
        assert result.found == 1 / 4
        assert result.met == 1.0

    def test_null_prediction_keeps_phone_answer(self) -> None:
        frame = _frame([_scan(predicted_round_trip_ms=None)])
        assert not decide_escalations(frame, 1000)[0]
        assert decide_escalations(frame, None)[0]

    def test_explicit_prediction_overrides_recorded(self) -> None:
        frame = _frame([_scan()])
        assert decide_escalations(frame, 250, np.array([100.0]))[0]


class TestPerBudgetSummary:
    # a: confident. b: unsure, fits 500. c: unsure, predicted 600 fits only 1000.
    frame = _frame(
        [
            _scan(image_score=0.9, phone_found=2.0),
            _scan(predicted_round_trip_ms=300.0, server_round_trip_ms=320.0),
            _scan(predicted_round_trip_ms=600.0, server_round_trip_ms=620.0, server_found=4.0),
        ]
    )

    def test_budget_500(self) -> None:
        result = replay_budget(self.frame, 500, resamples=RESAMPLES)
        # b offloads (wait 420 <= 500); c stays (wait 100); a stays.
        assert result.offload == pytest.approx(1 / 3)
        assert result.met == 1.0
        # credited 2 + 3 + 1 = 6 of 12 known.
        assert result.found == 0.5
        assert result.median_wait_ms == 100.0
        assert result.p90_wait_ms == pytest.approx(np.percentile([100, 420, 100], 90))
        assert result.calls_saved == 2
        assert result.saved_share == pytest.approx(2 / 3)

    def test_budget_1000_and_met_share(self) -> None:
        result = replay_budget(self.frame, 1000, resamples=RESAMPLES)
        # c offloads too: wait 720 <= 1000.
        assert result.offload == pytest.approx(2 / 3)
        assert result.found == pytest.approx((2 + 3 + 4) / 12)
        assert result.calls_saved == 1

    def test_budget_met_counts_late_offloads(self) -> None:
        # Predicted 100 fits a 300 budget but the real round trip is 400.
        frame = _frame([_scan(predicted_round_trip_ms=100.0, server_round_trip_ms=400.0)])
        result = replay_budget(frame, 300, resamples=RESAMPLES)
        assert result.offload == 1.0
        assert result.met == 0.0

    def test_intervals_present_and_bracket_point_for_constant_data(self) -> None:
        result = replay_budget(self.frame, 500, resamples=RESAMPLES)
        assert result.offload_ci is not None
        assert result.met_ci is not None
        assert result.met_ci.low == result.met_ci.high == 1.0
        assert result.found_ci is not None


class TestBaselines:
    frame = _frame(
        [
            _scan(phone_ms=100.0, server_round_trip_ms=150.0, phone_found=1.0, server_found=4.0),
            _scan(phone_ms=100.0, server_round_trip_ms=250.0, phone_found=3.0, server_found=2.0),
        ]
    )

    def test_always_phone(self) -> None:
        baseline = always_phone(self.frame, RESAMPLES)
        assert baseline.found == 0.5
        assert baseline.median_wait_ms == 100.0
        assert baseline.p90_wait_ms == 100.0
        assert baseline.found_ci is not None

    def test_always_server_with_budget_met(self) -> None:
        server = always_server(self.frame, RESAMPLES)
        assert server.baseline.found == 0.75
        # waits are the round trips alone: 150 and 250.
        assert server.baseline.median_wait_ms == 200.0
        assert server.baseline.p90_wait_ms == pytest.approx(np.percentile([150, 250], 90))
        met = {item.budget_ms: item.share for item in server.met}
        assert met == {300: 1.0, 400: 1.0, 500: 1.0, 600: 1.0, 800: 1.0, 1000: 1.0}
        assert all(item.budget_ms is not None for item in server.met)

    def test_always_server_exact_budget_is_met(self) -> None:
        frame = _frame([_scan(phone_ms=100.0, server_round_trip_ms=200.0)])
        met = {item.budget_ms: item.share for item in always_server(frame, RESAMPLES).met}
        assert met[300] == 1.0
        # Phone 150 + round trip 250 = 400 would miss 400-300; the round trip alone meets 300.
        long_phone = _frame([_scan(phone_ms=150.0, server_round_trip_ms=250.0)])
        assert {i.budget_ms: i.share for i in always_server(long_phone, RESAMPLES).met}[300] == 1.0

    def test_always_server_wait_has_no_phone_time(self) -> None:
        frame = _frame([_scan(phone_ms=900.0, server_round_trip_ms=120.0)])
        assert always_server(frame, RESAMPLES).baseline.median_wait_ms == 120.0


class TestOnTimeFound:
    # Round trips 150 / 250 / 450; phone 100 each; found 1,3,2 phone and 4,2,3 server of 4.
    frame = _frame(
        [
            _scan(server_round_trip_ms=150.0, phone_found=1.0, server_found=4.0),
            _scan(server_round_trip_ms=250.0, phone_found=3.0, server_found=2.0),
            _scan(server_round_trip_ms=450.0, phone_found=2.0, server_found=3.0),
        ]
    )

    def test_late_scan_contributes_zero(self) -> None:
        server = always_server(self.frame, RESAMPLES).baseline.on_time
        by_budget = {item.budget_ms: item.share for item in server}
        # 300 ms: only the first two are on time: (4 + 2) / 12.
        assert by_budget[300] == pytest.approx(6 / 12)
        # 400 ms: the 450 ms scan is still late.
        assert by_budget[400] == pytest.approx(6 / 12)
        assert by_budget[500] == pytest.approx(9 / 12)

    def test_always_phone_on_time_depends_on_phone_wait(self) -> None:
        phone = always_phone(self.frame, RESAMPLES).on_time
        assert {i.budget_ms: i.share for i in phone}[300] == pytest.approx(6 / 12)
        slow = _frame([_scan(phone_ms=700.0, phone_found=2.0)])
        by_budget = {i.budget_ms: i.share for i in always_phone(slow, RESAMPLES).on_time}
        assert by_budget[600] == 0.0
        assert by_budget[800] == pytest.approx(2 / 4)

    def test_every_budget_has_an_entry_with_an_interval(self) -> None:
        server = always_server(self.frame, RESAMPLES).baseline.on_time
        assert [i.budget_ms for i in server] == [b for b in BUDGETS_MS if b is not None]
        assert all(i.ci is not None for i in server)

    def test_cascade_on_time_found_by_hand(self) -> None:
        # Escalates: wait 100 + 250 = 350 > 300, so it finds nothing on time at 300.
        frame = _frame([_scan(), _scan(image_score=0.9, phone_found=2.0)])
        late = replay_budget(frame, 400, resamples=RESAMPLES)
        # First escalates (350 <= 400): 3 found; second stays: 2 found; of 8 known.
        assert late.on_time_found == pytest.approx(5 / 8)
        tight = replay_budget(_frame([_scan(server_round_trip_ms=350.0)]), 300, resamples=RESAMPLES)
        # Predicted 200 fits (100 + 200), real wait 450 misses 300: nothing on time.
        assert tight.found == 3 / 4
        assert tight.on_time_found == 0.0
        assert tight.on_time_found_ci is not None

    def test_no_budget_has_no_on_time_found(self) -> None:
        result = replay_budget(_frame([_scan()]), None, resamples=RESAMPLES)
        assert result.on_time_found is None
        assert result.on_time_found_ci is None

    def test_held_out_rows_carry_on_time_found(self) -> None:
        comparison = compute_replay(_many(50), RoundTripModel(0, 0, 0, 0), RESAMPLES).comparison
        for row in (*comparison.recorded, *comparison.model):
            assert (row.on_time_found is None) == (row.budget_ms is None)


class TestHeldOut:
    def test_is_the_tail_after_the_fit_fraction(self) -> None:
        frame = _frame([_scan(server_round_trip_ms=float(i)) for i in range(50)])
        tail = held_out(frame)
        assert len(tail) == 50 - int(50 * FIT_FRACTION)
        assert tail["server_round_trip_ms"].tolist() == list(range(40, 50))

    def test_split_precedes_the_usable_filter(self) -> None:
        rows = [_scan(server_round_trip_ms=float(i)) for i in range(50)]
        rows[3] = _scan(server_round_trip_ms=3.0, known_objects=0.0)  # fit portion
        rows[45] = _scan(server_round_trip_ms=45.0, known_objects=0.0)  # test portion
        tail = held_out(_frame(rows))
        # Split at the raw index 40, as the fit does, not at 80% of the 48 usable scans.
        assert tail["server_round_trip_ms"].tolist() == [40.0, 41, 42, 43, 44, 46, 47, 48, 49]

    def test_comparison_covers_only_the_tail(self) -> None:
        frame = _many(50)
        model = RoundTripModel(0.0, 0.0, 0.0, 0.0)
        result = compute_replay(frame, model, RESAMPLES)
        assert result.comparison.held_out_scans == 10
        expected = replay_budget(held_out(frame), 500, resamples=RESAMPLES)
        recorded = {r.budget_ms: r for r in result.comparison.recorded}
        assert recorded[500] == expected
        assert len(result.comparison.model) == len(BUDGETS_MS)

    def test_model_prediction_changes_the_model_results(self) -> None:
        frame = _frame([_scan() for _ in range(50)])
        slow = RoundTripModel(intercept_ms=10_000.0, ping_ms=0.0, upload_kb=0.0, idle_s=0.0)
        comparison = compute_replay(frame, slow, RESAMPLES).comparison
        by_budget = {r.budget_ms: r.offload for r in comparison.model}
        recorded = {r.budget_ms: r.offload for r in comparison.recorded}
        assert by_budget[1000] == 0.0
        assert recorded[1000] == 1.0

    def test_null_model_gives_skipped_result(self) -> None:
        comparison = compute_replay(_many(50), None, RESAMPLES).comparison
        assert comparison.skipped_reason == SKIPPED_REASON
        assert comparison.recorded == ()
        assert comparison.model == ()
        assert comparison.held_out_scans == 10


class TestModelPrediction:
    def test_linear_formula(self) -> None:
        model = RoundTripModel(intercept_ms=90.0, ping_ms=0.5, upload_kb=2.0, idle_s=10.0)
        frame = _frame([_scan(ping_ms=40.0, payload_bytes=50_000.0, idle_ms=3_000.0)])
        # 90 + 0.5*40 + 2*50 + 10*3 = 240.
        assert predict_round_trip(model, frame)[0] == pytest.approx(240.0)

    def test_floored_at_the_ping(self) -> None:
        model = RoundTripModel(intercept_ms=-500.0, ping_ms=0.0, upload_kb=0.0, idle_s=0.0)
        frame = _frame([_scan(ping_ms=75.0)])
        assert predict_round_trip(model, frame)[0] == 75.0


_FITTED = {
    "fitted_at": "2026-01-01T00:00:00Z",
    "intercept_ms": 1.0,
    "ping_ms": 2.0,
    "upload_kb": 3.0,
    "idle_s": 4.0,
    "fit_scans": 40,
    "test_scans": 10,
}


class TestLoadModel:
    def _load(self, tmp_path: Path, payload: object) -> LoadedModel:
        path = tmp_path / "model.json"
        path.write_text(json.dumps(payload))
        return load_model(path)

    def test_null_model(self, tmp_path: Path) -> None:
        assert self._load(tmp_path, {"version": 1, "model": None}) == LoadedModel(
            None, SKIPPED_REASON
        )

    def test_fitted_model(self, tmp_path: Path) -> None:
        loaded = self._load(tmp_path, {"version": 1, "model": {**_FITTED, "extra": 9}})
        assert loaded == LoadedModel(RoundTripModel(1.0, 2.0, 3.0, 4.0), None)

    @pytest.mark.parametrize(
        "payload",
        [
            [],
            {"version": 2, "model": None},
            {"version": 1},
            {"version": 1, "model": 5},
            {"version": 1, "model": {**_FITTED, "fitted_at": ""}},
            {"version": 1, "model": {k: v for k, v in _FITTED.items() if k != "idle_s"}},
            {"version": 1, "model": {**_FITTED, "ping_ms": "2"}},
            {"version": 1, "model": {**_FITTED, "ping_ms": True}},
            {"version": 1, "model": {**_FITTED, "fit_scans": None}},
        ],
    )
    def test_malformed_means_no_model_with_a_reason(self, tmp_path: Path, payload: object) -> None:
        loaded = self._load(tmp_path, payload)
        assert loaded.model is None
        assert loaded.reason

    def test_non_finite_field_means_no_model(self, tmp_path: Path) -> None:
        path = tmp_path / "model.json"
        path.write_text(json.dumps({"version": 1, "model": {**_FITTED, "ping_ms": float("nan")}}))
        loaded = load_model(path)
        assert loaded.model is None
        assert loaded.reason is not None and "ping_ms" in loaded.reason

    def test_invalid_json_means_no_model(self, tmp_path: Path) -> None:
        path = tmp_path / "model.json"
        path.write_text("{")
        assert load_model(path).model is None

    def test_reason_feeds_the_skipped_comparison(self) -> None:
        comparison = compute_replay(
            _many(50), None, RESAMPLES, no_model_reason="the model file version is unsupported"
        ).comparison
        assert comparison.skipped_reason == "the model file version is unsupported"


class TestComputeReplay:
    def test_counts_and_one_result_per_budget(self) -> None:
        frame = pd.concat([_many(50), _frame([_scan(known_objects=0.0)])], ignore_index=True)
        result = compute_replay(frame, None, RESAMPLES)
        assert result.used == 50
        assert result.left_out == 1
        assert [b.budget_ms for b in result.budgets] == list(BUDGETS_MS)
        assert BUDGETS_MS[-1] is None

    def test_calibration_total_counts_scans_the_reader_dropped(self) -> None:
        result = compute_replay(_many(50), None, RESAMPLES, calibration_total=53)
        assert result.used == 50
        assert result.left_out == 3

    def test_same_input_gives_equal_results(self) -> None:
        model = RoundTripModel(90.0, 0.8, 0.9, 14.0)
        first = compute_replay(_many(50), model, RESAMPLES)
        second = compute_replay(_many(50), model, RESAMPLES)
        assert first == second
