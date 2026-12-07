"""Live-evaluation numbers over the condition-labelled scan frame.

Every function takes the frame from `windows.label_scans` (one row per scan,
with a `condition` column). Results are keyed by condition, plus `OVERALL` for
all rows. A group with no data gives `None`, never 0.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.typing import NDArray

OVERALL = "overall"
ALL_PATHS = "all"
PATHS = ("phone", "server", "phone_kept")
KEPT_REASONS = ("over_budget", "no_estimate", "server_failed")
STAGE_COLUMNS = {
    "prepare": "phone_prepare_ms",
    "decode": "phone_decode_ms",
    "model": "phone_model_ms",
    "postprocess": "phone_postprocess_ms",
}
DECOMPOSITION_TOLERANCE_MS = 0.01
DEFAULT_RESAMPLES = 10_000
CALIBRATION_SOURCE = "calibration"

Floats = NDArray[np.float64]


@dataclass(frozen=True)
class Interval:
    """A percentile 95% bootstrap interval."""

    low: float
    high: float


def bootstrap_ci(
    data: Floats,
    statistic: Callable[[Floats], float],
    seed: int = 0,
    resamples: int = DEFAULT_RESAMPLES,
) -> Interval | None:
    """Percentile 95% interval of `statistic` over scans resampled with replacement.

    `data` is 1-D values or 2-D rows (resampled along axis 0). Deterministic for
    a given seed. Returns None for empty data or when every resample is undefined.
    """
    count = len(data)
    if count == 0:
        return None
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, count, size=(resamples, count))
    estimates = np.array([statistic(data[row]) for row in picks], dtype=np.float64)
    estimates = estimates[~np.isnan(estimates)]
    if estimates.size == 0:
        return None
    low, high = np.percentile(estimates, [2.5, 97.5])
    return Interval(float(low), float(high))


def _num(df: pd.DataFrame, column: str) -> Floats:
    values: Floats = pd.to_numeric(df[column], errors="coerce").to_numpy(dtype=np.float64)
    return values


def _condition_order(df: pd.DataFrame, conditions: Sequence[str] | None) -> tuple[str, ...]:
    """`conditions` without repeats, or the frame's conditions in order of first appearance."""
    listed = df["condition"].drop_duplicates() if conditions is None else conditions
    return tuple(dict.fromkeys(str(c) for c in listed))


def _groups(df: pd.DataFrame, conditions: Sequence[str] | None = None) -> dict[str, pd.DataFrame]:
    """`OVERALL` plus one group per condition; a listed condition with no scans is empty."""
    groups = {OVERALL: df}
    for condition in _condition_order(df, conditions):
        groups[condition] = df[df["condition"] == condition]
    return groups


def _median(values: Floats) -> float:
    return float(np.median(values))


def _share(flags: Floats) -> float:
    return float(np.mean(flags))


def split_calibration(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (calibration rows, every other row), before any window labelling."""
    is_calibration = df["photo_source"] == CALIBRATION_SOURCE
    return df[is_calibration], df[~is_calibration]


# ---- path split ----


@dataclass(frozen=True)
class PathSplit:
    """Where scans were answered. `server` includes reason `no_budget`."""

    n: int
    counts: dict[str, int]
    shares: dict[str, float]
    kept_by_reason: dict[str, int]


def path_split(
    df: pd.DataFrame, conditions: Sequence[str] | None = None
) -> dict[str, PathSplit | None]:
    """Path counts and shares, with `phone_kept` split by why it stayed on the phone."""
    result: dict[str, PathSplit | None] = {}
    for key, group in _groups(df, conditions).items():
        n = len(group)
        if n == 0:
            result[key] = None
            continue
        counts = {path: int((group["path"] == path).sum()) for path in PATHS}
        kept = group[group["path"] == "phone_kept"]
        result[key] = PathSplit(
            n=n,
            counts=counts,
            shares={path: counts[path] / n for path in PATHS},
            kept_by_reason={r: int((kept["reason"] == r).sum()) for r in KEPT_REASONS},
        )
    return result


# ---- latency ----


@dataclass(frozen=True)
class LatencyStats:
    """Total wait and phone-stage timings for one condition and path."""

    n: int
    median_wait_ms: float
    p90_wait_ms: float
    waits_ms: tuple[float, ...]
    budget_n: int
    budget_met_share: float | None
    budget_met_ci: Interval | None
    stage_median_ms: dict[str, float]
    decomposition_failures: int


def _latency_stats(group: pd.DataFrame, seed: int, resamples: int) -> LatencyStats | None:
    if len(group) == 0:
        return None
    waits = _num(group, "total_wait_ms")
    with_budget = group[group["budget_ms"].notna()]
    met = with_budget["budget_met"].to_numpy(dtype=np.float64)
    stage_sum = (
        _num(group, "phone_decode_ms")
        + _num(group, "phone_model_ms")
        + _num(group, "phone_postprocess_ms")
    )
    failures = np.abs(stage_sum - _num(group, "phone_ms")) > DECOMPOSITION_TOLERANCE_MS
    return LatencyStats(
        n=len(group),
        median_wait_ms=_median(waits),
        p90_wait_ms=float(np.percentile(waits, 90)),
        waits_ms=tuple(float(w) for w in waits),
        budget_n=len(met),
        budget_met_share=_share(met) if len(met) else None,
        budget_met_ci=bootstrap_ci(met, _share, seed, resamples),
        stage_median_ms={name: _median(_num(group, col)) for name, col in STAGE_COLUMNS.items()},
        decomposition_failures=int(failures.sum()),
    )


def latency(
    df: pd.DataFrame,
    seed: int = 0,
    resamples: int = DEFAULT_RESAMPLES,
    conditions: Sequence[str] | None = None,
) -> dict[str, dict[str, LatencyStats | None]]:
    """Latency per condition then path (`ALL_PATHS` for every path together)."""
    result: dict[str, dict[str, LatencyStats | None]] = {}
    for key, group in _groups(df, conditions).items():
        by_path = {ALL_PATHS: _latency_stats(group, seed, resamples)}
        for path in PATHS:
            by_path[path] = _latency_stats(group[group["path"] == path], seed, resamples)
        result[key] = by_path
    return result


# ---- accuracy cost ----


@dataclass(frozen=True)
class AccuracyCost:
    """Detections lost by routing, over sample scans with ground truth for both runs."""

    n: int
    phone_found: int
    server_found: int
    final_found: int
    known_objects: int
    accuracy_given_up: float | None
    accuracy_given_up_ci: Interval | None
    without_other_path: int


def _accuracy_given_up(rows: Floats) -> float:
    """Rows are (server_found, final_found, known_objects); a ratio of sums."""
    known = rows[:, 2].sum()
    if known == 0:
        return float("nan")
    return float((rows[:, 0].sum() - rows[:, 1].sum()) / known)


def accuracy_cost(
    df: pd.DataFrame,
    seed: int = 0,
    resamples: int = DEFAULT_RESAMPLES,
    conditions: Sequence[str] | None = None,
) -> dict[str, AccuracyCost | None]:
    """Accuracy given up = (sum server_found - sum final_found) / sum known_objects.

    Only scans taken with "also run the other path" on can be used, since a server-path
    scan always has a phone run. `without_other_path` counts sample scans answered on
    the phone with no server run (other than a failed one): a non-zero count means the
    toggle was off for some samples, which biases the usable set toward server scans.
    """
    result: dict[str, AccuracyCost | None] = {}
    for key, group in _groups(df, conditions).items():
        usable = group[
            (group["photo_source"] == "sample")
            & group["phone_found"].notna()
            & group["server_found"].notna()
            & group["known_objects"].notna()
        ]
        samples = group[group["photo_source"] == "sample"]
        missing_server = samples[
            samples["path"].isin(("phone", "phone_kept"))
            & samples["server_found"].isna()
            & (samples["reason"] != "server_failed")
        ]
        without_other_path = len(missing_server)
        if len(usable) == 0 and without_other_path == 0:
            result[key] = None
            continue
        phone = _num(usable, "phone_found")
        server = _num(usable, "server_found")
        known = _num(usable, "known_objects")
        final = np.where(usable["path"].to_numpy() == "server", server, phone)
        rows = np.column_stack([server, final, known])
        known_total = int(known.sum())
        result[key] = AccuracyCost(
            n=len(usable),
            phone_found=int(phone.sum()),
            server_found=int(server.sum()),
            final_found=int(final.sum()),
            known_objects=known_total,
            accuracy_given_up=_accuracy_given_up(rows) if known_total else None,
            accuracy_given_up_ci=bootstrap_ci(rows, _accuracy_given_up, seed, resamples),
            without_other_path=without_other_path,
        )
    return result


# ---- compute saved ----


@dataclass(frozen=True)
class ComputeSaved:
    """Server work avoided by answering on the phone.

    The median server compute is the session median (over `compute_n` scans), shared
    by every row.
    """

    n: int
    avoided_calls: int
    avoided_share: float
    avoided_share_ci: Interval | None
    median_server_compute_ms: float | None
    compute_n: int
    gpu_saved_ms: float | None
    uploads_saved_bytes: int


def compute_saved(
    df: pd.DataFrame,
    seed: int = 0,
    resamples: int = DEFAULT_RESAMPLES,
    conditions: Sequence[str] | None = None,
) -> dict[str, ComputeSaved | None]:
    """Avoided calls are scans the cascade answered on the phone without calling the server.

    That is `path == 'phone'` plus `phone_kept` scans whose reason is not `server_failed`
    (over_budget and no_estimate never called; server_failed did). Counterfactual
    other-path runs are not cascade calls.
    """
    compute = _num(df, "server_compute_ms")
    compute = compute[~np.isnan(compute)]
    median = _median(compute) if compute.size else None
    result: dict[str, ComputeSaved | None] = {}
    for key, group in _groups(df, conditions).items():
        if len(group) == 0:
            result[key] = None
            continue
        avoided = (
            (group["path"] == "phone")
            | ((group["path"] == "phone_kept") & (group["reason"] != "server_failed"))
        ).to_numpy()
        flags = avoided.astype(np.float64)
        result[key] = ComputeSaved(
            n=len(group),
            avoided_calls=int(avoided.sum()),
            avoided_share=_share(flags),
            avoided_share_ci=bootstrap_ci(flags, _share, seed, resamples),
            median_server_compute_ms=median,
            compute_n=int(compute.size),
            gpu_saved_ms=None if median is None else float(avoided.sum()) * median,
            uploads_saved_bytes=int(group.loc[avoided, "payload_bytes"].sum()),
        )
    return result


# ---- prediction error ----


@dataclass(frozen=True)
class PredictionError:
    """Round-trip error (measured - predicted) over scans with both values."""

    n: int
    median_ms: float | None
    mean_abs_ms: float | None
    p90_abs_ms: float | None
    median_ci: Interval | None
    reached_server_without_prediction: int


def prediction_error(
    df: pd.DataFrame,
    seed: int = 0,
    resamples: int = DEFAULT_RESAMPLES,
    conditions: Sequence[str] | None = None,
) -> dict[str, PredictionError]:
    """Error statistics; `n == 0` gives None statistics but still the unpredicted count."""
    result: dict[str, PredictionError] = {}
    for key, group in _groups(df, conditions).items():
        reached = group["server_round_trip_ms"].notna()
        predicted = group["predicted_round_trip_ms"].notna()
        both = group[reached & predicted]
        missing = int((reached & ~predicted).sum())
        if len(both) == 0:
            result[key] = PredictionError(0, None, None, None, None, missing)
            continue
        error = _num(both, "server_round_trip_ms") - _num(both, "predicted_round_trip_ms")
        result[key] = PredictionError(
            n=len(both),
            median_ms=_median(error),
            mean_abs_ms=float(np.mean(np.abs(error))),
            p90_abs_ms=float(np.percentile(np.abs(error), 90)),
            median_ci=bootstrap_ci(error, _median, seed, resamples),
            reached_server_without_prediction=missing,
        )
    return result


# ---- everything ----


@dataclass(frozen=True)
class LiveMetrics:
    """Every live number; each dict is keyed by condition plus `OVERALL`."""

    conditions: tuple[str, ...]
    path_split: dict[str, PathSplit | None]
    latency: dict[str, dict[str, LatencyStats | None]]
    accuracy_cost: dict[str, AccuracyCost | None]
    compute_saved: dict[str, ComputeSaved | None]
    prediction_error: dict[str, PredictionError]


def compute_metrics(
    df: pd.DataFrame,
    seed: int = 0,
    resamples: int = DEFAULT_RESAMPLES,
    conditions: Sequence[str] | None = None,
) -> LiveMetrics:
    """Compute all metrics.

    `conditions` (the window labels, in file order) fixes the condition list and order,
    so a window with no scans still gets a "no data" row. Without it, conditions are
    those present in the frame, in order of first appearance.
    """
    return LiveMetrics(
        conditions=_condition_order(df, conditions),
        path_split=path_split(df, conditions),
        latency=latency(df, seed, resamples, conditions),
        accuracy_cost=accuracy_cost(df, seed, resamples, conditions),
        compute_saved=compute_saved(df, seed, resamples, conditions),
        prediction_error=prediction_error(df, seed, resamples, conditions),
    )


# ---- calibration accuracy ----


@dataclass(frozen=True)
class CalibrationAccuracy:
    """Objects found by each model on calibration scans, out of the known objects."""

    n: int
    known_objects: int
    phone_found: int
    server_found: int
    phone_share: float | None
    phone_share_ci: Interval | None
    server_share: float | None
    server_share_ci: Interval | None


def _found_share(rows: Floats, column: int) -> float:
    """Rows are (phone_found, server_found, known_objects); a ratio of sums."""
    known = rows[:, 2].sum()
    if known == 0:
        return float("nan")
    return float(rows[:, column].sum() / known)


def calibration_accuracy(
    df: pd.DataFrame, seed: int = 0, resamples: int = DEFAULT_RESAMPLES
) -> CalibrationAccuracy | None:
    """Phone vs server objects found out of known objects, over calibration rows.

    `df` is the calibration rows from `split_calibration`. Only rows with a server run
    and `known_objects > 0` count. None when no row qualifies.
    """
    known_all = pd.to_numeric(df["known_objects"], errors="coerce")
    usable = df[df["phone_found"].notna() & df["server_found"].notna() & (known_all > 0)]
    if len(usable) == 0:
        return None
    rows = np.column_stack(
        [_num(usable, "phone_found"), _num(usable, "server_found"), _num(usable, "known_objects")]
    )
    return CalibrationAccuracy(
        n=len(usable),
        known_objects=int(rows[:, 2].sum()),
        phone_found=int(rows[:, 0].sum()),
        server_found=int(rows[:, 1].sum()),
        phone_share=_found_share(rows, 0),
        phone_share_ci=bootstrap_ci(rows, lambda r: _found_share(r, 0), seed, resamples),
        server_share=_found_share(rows, 1),
        server_share_ci=bootstrap_ci(rows, lambda r: _found_share(r, 1), seed, resamples),
    )
