"""Tests for the findings text and the `run` command."""

from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from analysis.live.evaluate import REPORT_FILE, run
from analysis.live.figures import FIGURE_FILES
from analysis.live.metrics import compute_metrics
from analysis.live.report import build_report
from analysis.live.windows import Window
from tests.analysis.live.test_figures import _full_frame
from tests.analysis.live.test_records import _scan as _db_scan

RESAMPLES = 100
WINDOWS = [
    Window("wifi", datetime(2026, 12, 7, 19, tzinfo=UTC), datetime(2026, 12, 7, 20, tzinfo=UTC), 1),
    Window("lte", datetime(2026, 12, 7, 20, tzinfo=UTC), datetime(2026, 12, 7, 21, tzinfo=UTC), 2),
]


def _report(df: pd.DataFrame, excluded: int = 0) -> str:
    metrics = compute_metrics(df, resamples=RESAMPLES)
    return build_report(WINDOWS, metrics, analysed=len(df), excluded=excluded)


def test_report_shows_numbers_n_intervals_and_excluded_count() -> None:
    df = _full_frame()
    metrics = compute_metrics(df, resamples=RESAMPLES)
    text = build_report(WINDOWS, metrics, analysed=len(df), excluded=7)

    overall = metrics.path_split["overall"]
    assert overall is not None and overall.n == 5
    assert "Analysed scans: 5. Excluded scans (recorded outside every window): 7." in text
    assert "| wifi | 2026-12-07T19:00:00+00:00 | 2026-12-07T20:00:00+00:00 |" in text
    assert "| overall | 5 | 1 (20.0%) | 2 (40.0%) | 2 (40.0%) |" in text
    latency = metrics.latency["overall"]["all"]
    assert latency is not None and latency.budget_met_ci is not None
    assert f"{latency.budget_met_share:.1%} (n={latency.budget_n}) [" in text
    assert f"[{latency.budget_met_ci.low:.1%}, {latency.budget_met_ci.high:.1%}]" in text
    cost = metrics.accuracy_cost["overall"]
    assert cost is not None
    assert f"| overall | {cost.n} | {cost.phone_found} of {cost.known_objects} |" in text
    assert "(server found - final found) / known objects" in text


def test_report_says_no_data_for_empty_groups() -> None:
    df = _full_frame()
    df = df[df["condition"] == "wifi"]  # the lte window is listed but has no scans

    text = _report(df)

    assert "no data" in text
    assert "python -m analysis.live.evaluate" in text


def test_report_links_every_figure_by_relative_name() -> None:
    text = _report(_full_frame())

    for name in FIGURE_FILES:
        assert f"]({name})" in text


def test_report_is_deterministic() -> None:
    assert _report(_full_frame()) == _report(_full_frame())


def test_report_with_no_scans_says_no_data() -> None:
    text = _report(_full_frame().iloc[0:0], excluded=3)

    assert "no data: no scans fall inside any window." in text
    assert "Analysed scans: 0. Excluded scans (recorded outside every window): 3." in text


def _write_windows(path: Path) -> None:
    path.write_text(
        "label,start,end\n"
        "wifi,2026-12-07T19:00:00+00:00,2026-12-07T20:00:00+00:00\n"
        "lte,2026-12-07T20:00:00+00:00,2026-12-07T21:00:00+00:00\n"
    )


def test_run_with_no_scans_writes_a_no_data_findings_file(
    postgres_engine: Engine, tmp_path: Path
) -> None:
    windows = tmp_path / "windows.csv"
    _write_windows(windows)
    out_dir = tmp_path / "out"

    run(postgres_engine, windows, out_dir, resamples=RESAMPLES)

    assert "no data" in (out_dir / REPORT_FILE).read_text()
    for name in FIGURE_FILES:
        assert (out_dir / name).exists()


def test_run_labels_scans_and_counts_excluded(postgres_engine: Engine, tmp_path: Path) -> None:
    windows = tmp_path / "windows.csv"
    _write_windows(windows)
    with Session(postgres_engine) as session:
        session.add_all(
            [
                _db_scan(datetime(2026, 12, 7, 19, 30, tzinfo=UTC)),
                _db_scan(datetime(2026, 12, 7, 20, 30, tzinfo=UTC)),
                _db_scan(datetime(2026, 12, 7, 22, 0, tzinfo=UTC)),
            ]
        )
        session.commit()

    run(postgres_engine, windows, tmp_path, resamples=RESAMPLES)

    text = (tmp_path / REPORT_FILE).read_text()
    assert "Analysed scans: 2. Excluded scans (recorded outside every window): 1." in text


def test_run_stops_on_a_bad_windows_file_before_writing(
    postgres_engine: Engine, tmp_path: Path
) -> None:
    windows = tmp_path / "windows.csv"
    windows.write_text("label,start,end\nwifi,not-a-time,2026-12-07T20:00:00+00:00\n")
    out_dir = tmp_path / "out"

    with pytest.raises(ValueError, match="bad time"):
        run(postgres_engine, windows, out_dir, resamples=RESAMPLES)

    assert not out_dir.exists()
