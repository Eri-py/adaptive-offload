"""Render the live-evaluation figures and findings file.

    python -m analysis.live.evaluate [--windows PATH] [--out-dir PATH]

The windows are validated first; everything is computed and rendered in memory;
only then are the PNGs and `live-evaluation.md` written.
"""

import argparse
from pathlib import Path

from common.db import get_engine
from dotenv import load_dotenv
from sqlalchemy import Engine

from analysis.live.figures import render_figures, save_figures
from analysis.live.metrics import (
    DEFAULT_RESAMPLES,
    calibration_accuracy,
    compute_metrics,
    split_calibration,
)
from analysis.live.records import read_scans
from analysis.live.report import build_report
from analysis.live.windows import label_scans, load_windows

_TRAINING_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = _TRAINING_DIR / ".env"
_FINDINGS_DIR = _TRAINING_DIR.parent / "findings"
DEFAULT_WINDOWS = _FINDINGS_DIR / "live-evaluation-windows.csv"
REPORT_FILE = "live-evaluation.md"


def run(
    engine: Engine,
    windows_path: Path,
    out_dir: Path,
    resamples: int = DEFAULT_RESAMPLES,
) -> None:
    """Label, compute and render everything, then write the PNGs and the findings file."""
    windows = load_windows(windows_path)
    calibration_rows, scans = split_calibration(read_scans(engine))
    labelled, excluded = label_scans(scans, windows)
    calibration = calibration_accuracy(calibration_rows, resamples=resamples)
    metrics = compute_metrics(labelled, resamples=resamples, conditions=[w.label for w in windows])
    figures = render_figures(labelled, metrics)
    text = build_report(
        windows,
        metrics,
        analysed=len(labelled),
        excluded=excluded,
        calibration=calibration,
    )
    save_figures(figures, out_dir)
    (out_dir / REPORT_FILE).write_text(text)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--windows", type=Path, default=DEFAULT_WINDOWS, help="Windows CSV.")
    parser.add_argument("--out-dir", type=Path, default=_FINDINGS_DIR, help="Output directory.")
    args = parser.parse_args()

    load_windows(args.windows)  # fail on a bad windows file before touching the database
    load_dotenv(ENV_PATH)
    run(get_engine(), args.windows, args.out_dir)


if __name__ == "__main__":
    main()
