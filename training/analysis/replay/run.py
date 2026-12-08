"""Replay the routing rule over the calibration scans and write the findings.

    python -m analysis.replay.run [--model PATH] [--findings-dir PATH]

Nothing is written when there are too few usable scans.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
from common.db import get_engine
from common.models import DetectionScan
from dotenv import load_dotenv
from sqlalchemy import Engine, func, select

from analysis.latency.fit import (
    DEFAULT_FINDINGS_DIR,
    DEFAULT_MODEL_PATH,
    ENV_PATH,
    TooFewScansError,
)
from analysis.latency.records import CALIBRATION_SOURCE, read_calibration_scans
from analysis.live.metrics import DEFAULT_RESAMPLES
from analysis.replay.replay import (
    SKIPPED_REASON,
    ReplayResults,
    compute_replay,
    filter_usable,
    load_model,
)
from analysis.replay.report import (
    FIGURE_FILE,
    REPORT_FILE,
    build_report,
    render_figure,
    save_figure,
)


def count_calibration_scans(engine: Engine) -> int:
    """Every calibration scan, including those the fit's reader drops as unmeasured."""
    query = (
        select(func.count())
        .select_from(DetectionScan)
        .where(DetectionScan.photo_source == CALIBRATION_SOURCE)
    )
    with engine.connect() as connection:
        return int(connection.execute(query).scalar_one())


def run(
    engine: Engine,
    model_path: Path,
    findings_dir: Path,
    resamples: int = DEFAULT_RESAMPLES,
) -> ReplayResults:
    """Replay, then write the findings and figure. Raises `TooFewScansError` first."""
    scans = read_calibration_scans(engine)
    loaded = load_model(model_path)
    results = compute_replay(
        scans,
        loaded.model,
        resamples,
        count_calibration_scans(engine),
        loaded.reason or SKIPPED_REASON,
    )
    times = filter_usable(scans).frame["recorded_at"]
    report = build_report(
        results, pd.Timestamp(times.iloc[0]).isoformat(), pd.Timestamp(times.iloc[-1]).isoformat()
    )
    figure = render_figure(results)
    findings_dir.mkdir(parents=True, exist_ok=True)
    (findings_dir / REPORT_FILE).write_text(report)
    save_figure(figure, findings_dir / FIGURE_FILE)
    return results


def summary(results: ReplayResults, findings_dir: Path) -> str:
    """Console text for a successful replay: scan counts and the written paths."""
    return "\n".join(
        [
            f"Scans: {results.used} used, {results.left_out} left out",
            f"Wrote {findings_dir / REPORT_FILE}",
            f"Wrote {findings_dir / FIGURE_FILE}",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--findings-dir", type=Path, default=DEFAULT_FINDINGS_DIR)
    args = parser.parse_args()
    load_dotenv(ENV_PATH)
    try:
        results = run(get_engine(), args.model, args.findings_dir)
    except TooFewScansError as error:
        print(error)
        return 1
    print(summary(results, args.findings_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
