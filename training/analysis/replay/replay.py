"""Replay the app's routing rule over the calibration scans.

Every calibration scan holds a real phone run, a real server round trip and the
ground truth, so the deterministic rule in `app/services/cascadeRule.ts` can be
replayed under any budget. All functions are pure over a scan DataFrame shaped like
`analysis.latency.records.read_calibration_scans`.
"""

import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from analysis.latency.fit import FIT_FRACTION, MIN_SCANS, TooFewScansError
from analysis.live.metrics import DEFAULT_RESAMPLES, Interval, bootstrap_ci

BUDGETS_MS: tuple[int | None, ...] = (300, 400, 500, 600, 800, 1000, None)
MODEL_VERSION = 1
SKIPPED_REASON = "the app ships no fitted model"

# One fixed seed per statistic, so a rerun reproduces every interval.
_SEED_OFFLOAD = 11
_SEED_MET = 12
_SEED_FOUND = 13
_SEED_PHONE_FOUND = 14
_SEED_SERVER_FOUND = 15
_SEED_SERVER_MET = 16
_SEED_ON_TIME = 17
_SEED_PHONE_ON_TIME = 18
_SEED_SERVER_ON_TIME = 19

_REQUIRED_COLUMNS = ("server_round_trip_ms", "phone_found", "server_found")
# Columns of the resampled row matrix.
_ESCALATED, _MET, _CREDITED, _KNOWN = range(4)
_ON_TIME, _ON_TIME_KNOWN = range(2)

Floats = NDArray[np.float64]
Statistic = Callable[[Floats], float]


@dataclass(frozen=True)
class UsableScans:
    frame: pd.DataFrame
    left_out: int


@dataclass(frozen=True)
class RoundTripModel:
    intercept_ms: float
    ping_ms: float
    upload_kb: float
    idle_s: float


@dataclass(frozen=True)
class OnTimeFound:
    """Objects found by answers within `budget_ms`; a late answer finds nothing."""

    budget_ms: int
    share: float
    ci: Interval | None


@dataclass(frozen=True)
class BudgetResult:
    """Replay of one budget (`None` = no budget). `met` is None without a budget."""

    budget_ms: int | None
    offload: float
    offload_ci: Interval | None
    met: float | None
    met_ci: Interval | None
    found: float
    found_ci: Interval | None
    on_time_found: float | None
    on_time_found_ci: Interval | None
    median_wait_ms: float
    p90_wait_ms: float
    calls_saved: int
    saved_share: float


@dataclass(frozen=True)
class ServerMet:
    budget_ms: int
    share: float
    ci: Interval | None


@dataclass(frozen=True)
class Baseline:
    found: float
    found_ci: Interval | None
    median_wait_ms: float
    p90_wait_ms: float
    on_time: tuple[OnTimeFound, ...]


@dataclass(frozen=True)
class AlwaysServer:
    baseline: Baseline
    met: tuple[ServerMet, ...]


@dataclass(frozen=True)
class EstimatorComparison:
    """Held-out comparison; `skipped_reason` is set (and results empty) when skipped."""

    held_out_scans: int
    recorded: tuple[BudgetResult, ...]
    model: tuple[BudgetResult, ...]
    skipped_reason: str | None


@dataclass(frozen=True)
class ReplayResults:
    used: int
    left_out: int
    budgets: tuple[BudgetResult, ...]
    always_phone: Baseline
    always_server: AlwaysServer
    comparison: EstimatorComparison


def _usable_rows(scans: pd.DataFrame) -> pd.DataFrame:
    """Scans with a round trip, both found counts and ground truth above zero."""
    mask = scans[list(_REQUIRED_COLUMNS)].notna().all(axis=1)
    known = pd.to_numeric(scans["known_objects"], errors="coerce")
    mask &= (known > 0).to_numpy()
    return scans[mask].reset_index(drop=True)


def filter_usable(scans: pd.DataFrame) -> UsableScans:
    """Keep scans with a round trip, both found counts and ground truth above zero."""
    usable = _usable_rows(scans)
    if len(usable) < MIN_SCANS:
        raise TooFewScansError(len(usable))
    return UsableScans(usable, len(scans) - len(usable))


def _column(frame: pd.DataFrame, name: str) -> Floats:
    values: Floats = pd.to_numeric(frame[name], errors="coerce").to_numpy(dtype=np.float64)
    return values


def decide_escalations(
    frame: pd.DataFrame, budget_ms: int | None, predicted: Floats | None = None
) -> NDArray[np.bool_]:
    """Vectorised `decideCascade`: True where the scan goes to the server.

    `predicted` defaults to the recorded `predicted_round_trip_ms`. A missing (NaN)
    prediction under a budget keeps the phone's answer, as the app does.
    """
    unsure = _column(frame, "image_score") < _column(frame, "threshold")
    if budget_ms is None:
        escalate: NDArray[np.bool_] = unsure
        return escalate
    if predicted is None:
        predicted = _column(frame, "predicted_round_trip_ms")
    remaining = budget_ms - _column(frame, "phone_ms")
    with np.errstate(invalid="ignore"):
        fits: NDArray[np.bool_] = predicted <= remaining
    return unsure & fits


def _share(rows: Floats, column: int) -> float:
    return float(np.mean(rows[:, column]))


def _found_share(rows: Floats) -> float:
    known = float(np.sum(rows[:, _KNOWN]))
    return float(np.sum(rows[:, _CREDITED])) / known if known > 0 else float("nan")


def _on_time_share(rows: Floats) -> float:
    """Found objects over known objects, for rows of (on-time found, known)."""
    known = float(np.sum(rows[:, _ON_TIME_KNOWN]))
    return float(np.sum(rows[:, _ON_TIME])) / known if known > 0 else float("nan")


def _on_time_found(
    credited: Floats,
    known: Floats,
    waits: Floats,
    budget_ms: int,
    seed: int,
    resamples: int,
) -> tuple[float, Interval | None]:
    """On-time objects found at `budget_ms`: credited counts of answers within it."""
    rows = np.column_stack([credited * (waits <= budget_ms), known])
    return _on_time_share(rows), bootstrap_ci(rows, _on_time_share, seed, resamples)


def _on_time_per_budget(
    credited: Floats, known: Floats, waits: Floats, seed: int, resamples: int
) -> tuple[OnTimeFound, ...]:
    entries = []
    for budget in BUDGETS_MS:
        if budget is not None:
            share, ci = _on_time_found(credited, known, waits, budget, seed, resamples)
            entries.append(OnTimeFound(budget, share, ci))
    return tuple(entries)


def _column_share(column: int) -> Statistic:
    return lambda rows: _share(rows, column)


def _baseline(
    waits: Floats, rows: Floats, seed: int, on_time_seed: int, resamples: int
) -> Baseline:
    return Baseline(
        found=_found_share(rows),
        found_ci=bootstrap_ci(rows, _found_share, seed, resamples),
        median_wait_ms=float(np.median(waits)),
        p90_wait_ms=float(np.percentile(waits, 90)),
        on_time=_on_time_per_budget(
            rows[:, _CREDITED], rows[:, _KNOWN], waits, on_time_seed, resamples
        ),
    )


def replay_budget(
    frame: pd.DataFrame,
    budget_ms: int | None,
    predicted: Floats | None = None,
    resamples: int = DEFAULT_RESAMPLES,
) -> BudgetResult:
    """Replay the rule on `frame` under one budget."""
    escalated = decide_escalations(frame, budget_ms, predicted)
    phone_ms = _column(frame, "phone_ms")
    waits = np.where(escalated, phone_ms + _column(frame, "server_round_trip_ms"), phone_ms)
    credited = np.where(escalated, _column(frame, "server_found"), _column(frame, "phone_found"))
    met = np.zeros(len(frame)) if budget_ms is None else (waits <= budget_ms).astype(np.float64)
    rows = np.column_stack(
        [escalated.astype(np.float64), met, credited, _column(frame, "known_objects")]
    )
    on_time, on_time_ci = (
        (None, None)
        if budget_ms is None
        else _on_time_found(
            credited, _column(frame, "known_objects"), waits, budget_ms, _SEED_ON_TIME, resamples
        )
    )
    saved = int(len(frame) - np.count_nonzero(escalated))
    return BudgetResult(
        budget_ms=budget_ms,
        offload=_share(rows, _ESCALATED),
        offload_ci=bootstrap_ci(rows, _column_share(_ESCALATED), _SEED_OFFLOAD, resamples),
        met=None if budget_ms is None else _share(rows, _MET),
        met_ci=None
        if budget_ms is None
        else bootstrap_ci(rows, _column_share(_MET), _SEED_MET, resamples),
        found=_found_share(rows),
        found_ci=bootstrap_ci(rows, _found_share, _SEED_FOUND, resamples),
        on_time_found=on_time,
        on_time_found_ci=on_time_ci,
        median_wait_ms=float(np.median(waits)),
        p90_wait_ms=float(np.percentile(waits, 90)),
        calls_saved=saved,
        saved_share=saved / len(frame),
    )


def replay_budgets(
    frame: pd.DataFrame,
    predicted: Floats | None = None,
    resamples: int = DEFAULT_RESAMPLES,
) -> tuple[BudgetResult, ...]:
    return tuple(replay_budget(frame, budget, predicted, resamples) for budget in BUDGETS_MS)


def always_phone(frame: pd.DataFrame, resamples: int = DEFAULT_RESAMPLES) -> Baseline:
    rows = np.column_stack(
        [
            np.zeros(len(frame)),
            np.zeros(len(frame)),
            _column(frame, "phone_found"),
            _column(frame, "known_objects"),
        ]
    )
    return _baseline(
        _column(frame, "phone_ms"), rows, _SEED_PHONE_FOUND, _SEED_PHONE_ON_TIME, resamples
    )


def always_server(frame: pd.DataFrame, resamples: int = DEFAULT_RESAMPLES) -> AlwaysServer:
    # Always offloading never runs the phone model, so the wait is the round trip alone.
    waits = _column(frame, "server_round_trip_ms")
    rows = np.column_stack(
        [
            np.ones(len(frame)),
            np.zeros(len(frame)),
            _column(frame, "server_found"),
            _column(frame, "known_objects"),
        ]
    )
    met = []
    for budget in BUDGETS_MS:
        if budget is None:
            continue
        flags = (waits <= budget).astype(np.float64)
        met.append(
            ServerMet(
                budget,
                float(np.mean(flags)),
                bootstrap_ci(flags, lambda v: float(np.mean(v)), _SEED_SERVER_MET, resamples),
            )
        )
    return AlwaysServer(
        _baseline(waits, rows, _SEED_SERVER_FOUND, _SEED_SERVER_ON_TIME, resamples), tuple(met)
    )


@dataclass(frozen=True)
class LoadedModel:
    """The result of `load_model`: a model, or None with the reason there is none."""

    model: RoundTripModel | None
    reason: str | None


_NO_MODEL = LoadedModel(None, SKIPPED_REASON)
_MODEL_NUMBER_FIELDS = ("intercept_ms", "ping_ms", "upload_kb", "idle_s", "fit_scans", "test_scans")


def _is_finite_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def load_model(path: Path) -> LoadedModel:
    """The app's model file, as `parseRoundTripModel` reads it. Never raises on content.

    A missing model, a wrong version or a malformed field means no model, with the
    reason that feeds `skipped_reason`.
    """
    try:
        root = json.loads(path.read_text())
    except json.JSONDecodeError:
        return LoadedModel(None, "the model file is not valid JSON")
    if not isinstance(root, dict):
        return LoadedModel(None, "the model file is not an object")
    if root.get("version") != MODEL_VERSION:
        return LoadedModel(None, "the model file version is unsupported")
    raw = root.get("model")
    if raw is None:
        return _NO_MODEL
    if not isinstance(raw, dict):
        return LoadedModel(None, "the model entry is not an object")
    fitted_at = raw.get("fitted_at")
    if not isinstance(fitted_at, str) or fitted_at == "":
        return LoadedModel(None, "the model is missing fitted_at")
    for field in _MODEL_NUMBER_FIELDS:
        if not _is_finite_number(raw.get(field)):
            return LoadedModel(None, f"the model field {field} is missing or not a finite number")
    return LoadedModel(
        RoundTripModel(
            intercept_ms=float(raw["intercept_ms"]),
            ping_ms=float(raw["ping_ms"]),
            upload_kb=float(raw["upload_kb"]),
            idle_s=float(raw["idle_s"]),
        ),
        None,
    )


def predict_round_trip(model: RoundTripModel, frame: pd.DataFrame) -> Floats:
    """The model's round trip per scan, floored at the ping (as `roundTripModel.ts`)."""
    ping = _column(frame, "ping_ms")
    raw = (
        model.intercept_ms
        + model.ping_ms * ping
        + model.upload_kb * _column(frame, "payload_bytes") / 1000.0
        + model.idle_s * _column(frame, "idle_ms") / 1000.0
    )
    floored: Floats = np.maximum(ping, raw)
    return floored


def held_out(scans: pd.DataFrame) -> pd.DataFrame:
    """The usable scans in the fit's own test split.

    `scans` is the `read_calibration_scans` frame. It is split at the fit's index
    first, so the tail is exactly what the fit scored on; only then are unusable
    scans dropped from it.
    """
    return _usable_rows(scans.iloc[int(len(scans) * FIT_FRACTION) :])


def compare_estimators(
    scans: pd.DataFrame,
    model: RoundTripModel | None,
    resamples: int = DEFAULT_RESAMPLES,
    no_model_reason: str = SKIPPED_REASON,
) -> EstimatorComparison:
    tail = held_out(scans)
    if model is None:
        return EstimatorComparison(len(tail), (), (), no_model_reason)
    return EstimatorComparison(
        held_out_scans=len(tail),
        recorded=replay_budgets(tail, None, resamples),
        model=replay_budgets(tail, predict_round_trip(model, tail), resamples),
        skipped_reason=None,
    )


def compute_replay(
    scans: pd.DataFrame,
    model: RoundTripModel | None,
    resamples: int = DEFAULT_RESAMPLES,
    calibration_total: int | None = None,
    no_model_reason: str = SKIPPED_REASON,
) -> ReplayResults:
    """Everything the findings report, computed before anything is written.

    `calibration_total` counts every calibration scan, including the ones
    `read_calibration_scans` drops (no round trip, ping or idle gap); it defaults to
    `len(scans)`. Left out is that total minus the scans used. `no_model_reason`
    is why the estimator comparison is skipped when `model` is None.
    """
    usable = filter_usable(scans)
    frame = usable.frame
    return ReplayResults(
        used=len(frame),
        left_out=(len(scans) if calibration_total is None else calibration_total) - len(frame),
        budgets=replay_budgets(frame, None, resamples),
        always_phone=always_phone(frame, resamples),
        always_server=always_server(frame, resamples),
        comparison=compare_estimators(scans, model, resamples, no_model_reason),
    )
