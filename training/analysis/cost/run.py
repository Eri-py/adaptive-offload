"""Build the server cost curve and write the findings.

    python -m analysis.cost.run [--config PATH] [--findings-dir PATH]

Nothing is written when validation, test or calibration data is missing.
"""

import argparse
import sys
from pathlib import Path

from common.db import get_engine
from dotenv import load_dotenv
from sqlalchemy import Engine

from analysis.cost.curve import CostCurve, compute_curve
from analysis.cost.report import FIGURE_FILE, REPORT_FILE, build_report, render_figure, save_figure
from analysis.latency.fit import DEFAULT_FINDINGS_DIR, ENV_PATH, TooFewScansError
from analysis.latency.records import read_calibration_scans
from analysis.live.metrics import DEFAULT_RESAMPLES
from analysis.replay.replay import filter_usable
from coco.cascade import config, detection_config
from coco.cascade.store import read_records


class MissingDataError(Exception):
    """A record split the curve needs has no rows."""

    def __init__(self, source: str) -> None:
        super().__init__(f"No {source} records found; nothing written")
        self.source = source


def run(
    engine: Engine,
    config_path: Path,
    findings_dir: Path,
    resamples: int = DEFAULT_RESAMPLES,
) -> CostCurve:
    """Compute and render, then write the findings and figure.

    Raises `MissingDataError` or `TooFewScansError` before anything is written.
    """
    validation = read_records(engine, "validation")
    if validation.empty:
        raise MissingDataError("validation")
    test = read_records(engine, "test")
    if test.empty:
        raise MissingDataError("test")
    calibration = filter_usable(read_calibration_scans(engine))
    gflops = detection_config.read(config_path).gflops
    curve = compute_curve(validation, test, calibration, gflops, resamples)
    report = build_report(curve)
    figure = render_figure(curve)
    findings_dir.mkdir(parents=True, exist_ok=True)
    (findings_dir / REPORT_FILE).write_text(report)
    save_figure(figure, findings_dir / FIGURE_FILE)
    return curve


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--config", type=Path, default=config.DETECTION_CONFIG_PATH)
    parser.add_argument("--findings-dir", type=Path, default=DEFAULT_FINDINGS_DIR)
    args = parser.parse_args()
    load_dotenv(ENV_PATH)
    try:
        run(get_engine(), args.config, args.findings_dir)
    except (MissingDataError, TooFewScansError) as error:
        print(error)
        return 1
    print(f"Wrote {args.findings_dir / REPORT_FILE}")
    print(f"Wrote {args.findings_dir / FIGURE_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
