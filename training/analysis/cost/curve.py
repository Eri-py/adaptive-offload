"""The server cost curve: what each accuracy tolerance buys in avoided server work.

Thresholds are chosen on validation records only, then scored on the test records and
applied to the real-phone calibration scans. Everything here is pure over its inputs.
"""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from analysis.live.metrics import DEFAULT_RESAMPLES, Interval, bootstrap_ci
from analysis.replay.replay import UsableScans
from coco.cascade import config
from coco.cascade.evaluate import Interval as TestInterval
from coco.cascade.evaluate import Report, evaluate
from coco.cascade.tune import choose_threshold

TOLERANCES = (0.01, 0.02, 0.03, 0.05, 0.08)
SHIPPED_TOLERANCE = TOLERANCES[0]
SCANS_PER_UNIT = 1000

# One fixed seed per row, then one for the always-server interval.
_SEED_BASE = 31
_SEED_ALWAYS_SERVER = 30

Floats = NDArray[np.float64]


@dataclass(frozen=True)
class CurveRow:
    tolerance: float
    threshold: float
    calls_avoided_share: float  # test split
    given_up: TestInterval  # test accuracy lost against always-server
    random_given_up: float  # accuracy lost by keeping the same share on the phone at random
    gflops_avoided: float  # server GFLOPs avoided per 1,000 scans
    phone_escalated: float  # share of calibration scans below the threshold
    phone_found: float  # calibration objects found over known
    phone_found_ci: Interval | None


@dataclass(frozen=True)
class CostCurve:
    rows: tuple[CurveRow, ...]
    test_images: int
    local_accuracy: float  # always-phone, test
    server_accuracy: float  # always-server, test
    shipped_threshold: float  # the app's `detection.json` value, for the report to compare
    calibration_scans: int
    calibration_left_out: int
    always_server_found: float
    always_server_found_ci: Interval | None
    phone_gflops: float
    server_gflops: float


def _found_share(rows: Floats) -> float:
    """Credited over known for rows of `[credited, known]`."""
    return float(rows[:, 0].sum() / rows[:, 1].sum())


def _column(frame: pd.DataFrame, name: str) -> Floats:
    values: Floats = pd.to_numeric(frame[name], errors="coerce").to_numpy(dtype=np.float64)
    return values


def _row(
    index: int,
    tolerance: float,
    validation: pd.DataFrame,
    test: pd.DataFrame,
    scans: pd.DataFrame,
    server_gflops: float,
    resamples: int,
) -> tuple[CurveRow, Report]:
    """The row, and the test evaluation it came from."""
    threshold = choose_threshold(validation, tolerance).threshold
    report = evaluate(test, threshold)
    escalated = _column(scans, "image_score") < threshold
    credited = np.where(escalated, _column(scans, "server_found"), _column(scans, "phone_found"))
    pairs = np.column_stack([credited, _column(scans, "known_objects")])
    row = CurveRow(
        tolerance=tolerance,
        threshold=threshold,
        calls_avoided_share=report.calls_avoided_share,
        given_up=report.given_up,
        random_given_up=report.calls_avoided_share * (report.server.mean - report.local.mean),
        gflops_avoided=report.calls_avoided_share * SCANS_PER_UNIT * server_gflops,
        phone_escalated=float(escalated.mean()),
        phone_found=_found_share(pairs),
        phone_found_ci=bootstrap_ci(pairs, _found_share, _SEED_BASE + index, resamples),
    )
    return row, report


def compute_curve(
    validation: pd.DataFrame,
    test: pd.DataFrame,
    calibration: UsableScans,
    gflops: Mapping[str, float],
    shipped_threshold: float,
    resamples: int = DEFAULT_RESAMPLES,
) -> CostCurve:
    """The cost curve over `TOLERANCES`; `calibration` is the replay's usable scans.

    `shipped_threshold` is the app's configured threshold, carried so the report can check it.
    """
    scans = calibration.frame
    phone_gflops = gflops[config.PHONE_MODEL_NAME]
    server_gflops = gflops[config.SERVER_MODEL_NAME]
    evaluated = [
        _row(index, tolerance, validation, test, scans, server_gflops, resamples)
        for index, tolerance in enumerate(TOLERANCES)
    ]
    rows = tuple(row for row, _ in evaluated)
    # The baselines and image count do not depend on the threshold, so any report gives them.
    reference = evaluated[0][1]
    server_pairs = np.column_stack(
        [_column(scans, "server_found"), _column(scans, "known_objects")]
    )
    return CostCurve(
        rows=rows,
        test_images=reference.n_images,
        local_accuracy=reference.local.mean,
        server_accuracy=reference.server.mean,
        shipped_threshold=shipped_threshold,
        calibration_scans=len(scans),
        calibration_left_out=calibration.left_out,
        always_server_found=_found_share(server_pairs),
        always_server_found_ci=bootstrap_ci(
            server_pairs, _found_share, _SEED_ALWAYS_SERVER, resamples
        ),
        phone_gflops=phone_gflops,
        server_gflops=server_gflops,
    )
