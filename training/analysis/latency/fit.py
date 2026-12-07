"""Fit the round-trip latency model on calibration scans.

    python -m analysis.latency.fit [--out-model PATH] [--findings-dir PATH]

Least squares on `[1, ping_ms, payload_bytes / 1000, idle_ms / 1000]` against the
measured server round trip. The earliest 80% of scans fit; the rest test. Nothing is
written when there are too few usable scans.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from common.db import get_engine
from dotenv import load_dotenv
from numpy.typing import NDArray
from sqlalchemy import Engine

from analysis.latency.records import read_calibration_scans
from analysis.latency.report import (
    FIGURE_FILE,
    REPORT_FILE,
    ErrorStats,
    FitResult,
    build_report,
    render_figure,
    save_figure,
)

_TRAINING_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = _TRAINING_DIR / ".env"
_REPO_DIR = _TRAINING_DIR.parent
DEFAULT_FINDINGS_DIR = _REPO_DIR / "findings"
DEFAULT_MODEL_PATH = _REPO_DIR / "app" / "assets" / "models" / "round-trip-model.json"

MIN_SCANS = 30
FIT_FRACTION = 0.8
# Mirrors DEFAULT_PROBE_ALLOWANCE_MS in app/services/routerConfig.ts: the old
# estimate was the ping plus this fixed allowance.
BASELINE_ALLOWANCE_MS = 127
MODEL_VERSION = 1

Array = NDArray[np.float64]


class TooFewScansError(Exception):
    """Fewer usable calibration scans than `MIN_SCANS`."""

    def __init__(self, count: int) -> None:
        super().__init__(f"{count} usable calibration scans; need at least {MIN_SCANS}")
        self.count = count


@dataclass(frozen=True)
class _Design:
    features: Array
    measured: Array
    ping: Array


def _design(frame: pd.DataFrame) -> _Design:
    ping = frame["ping_ms"].to_numpy(dtype=float)
    features = np.column_stack(
        [
            np.ones(len(frame)),
            ping,
            frame["payload_bytes"].to_numpy(dtype=float) / 1000.0,
            frame["idle_ms"].to_numpy(dtype=float) / 1000.0,
        ]
    )
    return _Design(features, frame["server_round_trip_ms"].to_numpy(dtype=float), ping)


def _stats(predicted: Array, measured: Array) -> ErrorStats:
    absolute = np.abs(predicted - measured)
    return ErrorStats(
        median_abs_ms=float(np.median(absolute)),
        p90_abs_ms=float(np.percentile(absolute, 90)),
        mean_signed_ms=float(np.mean(predicted - measured)),
    )


def fit_scans(scans: pd.DataFrame) -> FitResult:
    """Fit on the earliest 80% of `scans` (already oldest first) and score on the rest."""
    if len(scans) < MIN_SCANS:
        raise TooFewScansError(len(scans))
    fit_count = int(len(scans) * FIT_FRACTION)
    fit_rows, test_rows = scans.iloc[:fit_count], scans.iloc[fit_count:]
    train, test = _design(fit_rows), _design(test_rows)
    coefficients, *_ = np.linalg.lstsq(train.features, train.measured, rcond=None)
    # The app never predicts below the ping (roundTripModel.ts), so score the same.
    predicted = np.maximum(test.features @ coefficients, test.ping)
    baseline = test.ping + BASELINE_ALLOWANCE_MS
    return FitResult(
        intercept_ms=float(coefficients[0]),
        ping_coef=float(coefficients[1]),
        upload_kb_coef=float(coefficients[2]),
        idle_s_coef=float(coefficients[3]),
        fit_scans=fit_count,
        test_scans=len(test_rows),
        fitted_at=pd.Timestamp(fit_rows["recorded_at"].iloc[-1]).isoformat(),
        first_scan_at=pd.Timestamp(scans["recorded_at"].iloc[0]).isoformat(),
        last_scan_at=pd.Timestamp(scans["recorded_at"].iloc[-1]).isoformat(),
        model_error=_stats(predicted, test.measured),
        baseline_error=_stats(baseline, test.measured),
        measured=test.measured.tolist(),
        model_predicted=predicted.tolist(),
        baseline_predicted=baseline.tolist(),
    )


def model_json(result: FitResult) -> str:
    """The app asset text, in the shape `parseRoundTripModel` reads."""
    payload = {
        "version": MODEL_VERSION,
        "model": {
            "fitted_at": result.fitted_at,
            "intercept_ms": result.intercept_ms,
            "ping_ms": result.ping_coef,
            "upload_kb": result.upload_kb_coef,
            "idle_s": result.idle_s_coef,
            "fit_scans": result.fit_scans,
            "test_scans": result.test_scans,
            "test": {
                "model": vars(result.model_error),
                "baseline": vars(result.baseline_error),
            },
        },
    }
    return json.dumps(payload, indent=2) + "\n"


def run(engine: Engine, out_model: Path, findings_dir: Path) -> FitResult:
    """Fit, then write the asset, findings and figure. Raises `TooFewScansError` first."""
    result = fit_scans(read_calibration_scans(engine))
    figure = render_figure(result)
    findings_dir.mkdir(parents=True, exist_ok=True)
    out_model.parent.mkdir(parents=True, exist_ok=True)
    out_model.write_text(model_json(result))
    (findings_dir / REPORT_FILE).write_text(build_report(result))
    save_figure(figure, findings_dir / FIGURE_FILE)
    return result


def _summary_row(label: str, stats: ErrorStats) -> str:
    return (
        f"{label}: median abs {stats.median_abs_ms:.1f} ms, p90 abs {stats.p90_abs_ms:.1f} ms, "
        f"mean signed {stats.mean_signed_ms:+.1f} ms"
    )


def summary(result: FitResult, out_model: Path, findings_dir: Path) -> str:
    """Console text for a successful fit: scan counts, test errors and the written paths."""
    return "\n".join(
        [
            f"Scans: {result.fit_scans} fit, {result.test_scans} test",
            _summary_row("Model", result.model_error),
            _summary_row("Baseline", result.baseline_error),
            f"Wrote {out_model}",
            f"Wrote {findings_dir / REPORT_FILE}",
            f"Wrote {findings_dir / FIGURE_FILE}",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--out-model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--findings-dir", type=Path, default=DEFAULT_FINDINGS_DIR)
    args = parser.parse_args()
    load_dotenv(ENV_PATH)
    try:
        result = run(get_engine(), args.out_model, args.findings_dir)
    except TooFewScansError as error:
        print(error)
        return 1
    print(summary(result, args.out_model, args.findings_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
