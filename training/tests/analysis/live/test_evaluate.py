"""End-to-end test of `analysis.live.evaluate.run` on real Postgres.

Scans are inserted across two condition windows, plus rows outside both; the findings
text is then checked against the numbers worked out by hand from the inserted rows.
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from analysis.live.evaluate import REPORT_FILE, run
from analysis.live.figures import FIGURE_FILES
from tests.analysis.live.test_records import _scan

RESAMPLES = 50


def _at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 7, hour, minute, tzinfo=UTC)


def _write_windows(path: Path) -> None:
    path.write_text(
        "label,start,end\n"
        "wifi,2026-12-07T19:00:00+00:00,2026-12-07T20:00:00+00:00\n"
        "lte,2026-12-07T20:00:00+00:00,2026-12-07T21:00:00+00:00\n"
    )


def _insert_scans(engine: Engine) -> None:
    """Nine scans in two windows (all three paths, every kept reason) and two outside."""
    scans = [
        # wifi window
        _scan(  # sample answered on the phone; the server run was recorded for comparison
            _at(19, 5),
            sample_image_id=1,
            phone_found=2,
            server_found=3,
            known_objects=4,
            other_path_recorded=True,
        ),
        _scan(  # sample sent to the server, prediction made
            _at(19, 10),
            path="server",
            reason="fits",
            sample_image_id=2,
            phone_found=1,
            server_found=3,
            known_objects=4,
            budget_ms=400.0,
            server_round_trip_ms=200.0,
            predicted_round_trip_ms=180.0,
            server_compute_ms=50.0,
        ),
        _scan(  # sample kept on the phone, server counterfactual recorded
            _at(19, 15),
            path="phone_kept",
            reason="over_budget",
            sample_image_id=3,
            phone_found=2,
            server_found=3,
            known_objects=4,
            budget_ms=400.0,
            server_round_trip_ms=300.0,
            predicted_round_trip_ms=250.0,
            server_compute_ms=60.0,
            other_path_recorded=True,
        ),
        _scan(_at(19, 20), photo_source="camera"),
        _scan(  # reached the server with no prediction
            _at(19, 25),
            photo_source="camera",
            path="server",
            reason="no_budget",
            server_round_trip_ms=250.0,
            server_compute_ms=40.0,
        ),
        # lte window
        _scan(
            _at(20, 5),
            path="phone_kept",
            reason="no_estimate",
            sample_image_id=4,
            phone_found=1,
            server_found=2,
            known_objects=3,
            server_round_trip_ms=400.0,
            server_compute_ms=55.0,
            other_path_recorded=True,
        ),
        _scan(
            _at(20, 10),
            path="server",
            reason="fits",
            sample_image_id=5,
            phone_found=0,
            server_found=3,
            known_objects=3,
            budget_ms=500.0,
            server_round_trip_ms=500.0,
            predicted_round_trip_ms=450.0,
            server_compute_ms=70.0,
        ),
        _scan(
            _at(20, 15),
            photo_source="library",
            path="phone_kept",
            reason="server_failed",
            escalation_failed=True,
        ),
        _scan(
            _at(20, 20),
            sample_image_id=6,
            phone_found=3,
            server_found=3,
            known_objects=3,
        ),
        # outside both windows (the end of a window is exclusive)
        _scan(_at(18, 59)),
        _scan(_at(21, 0)),
    ]
    with Session(engine) as session:
        session.add_all(scans)
        session.commit()


def _section(text: str, heading: str) -> str:
    """The text of one `## heading` section."""
    _, _, rest = text.partition(f"## {heading}\n")
    return rest.split("\n## ", 1)[0]


def test_run_reports_the_inserted_scans(postgres_engine: Engine, tmp_path: Path) -> None:
    windows = tmp_path / "windows.csv"
    _write_windows(windows)
    _insert_scans(postgres_engine)

    run(postgres_engine, windows, tmp_path, resamples=RESAMPLES)

    text = (tmp_path / REPORT_FILE).read_text()
    assert "Analysed scans: 9. Excluded scans (recorded outside every window): 2." in text

    split = _section(text, "Path split")
    assert "| wifi | 5 | 2 (40.0%) | 2 (40.0%) | 1 (20.0%) | over_budget 1, no_estimate 0" in split
    assert "| lte | 4 | 1 (25.0%) | 1 (25.0%) | 2 (50.0%) | over_budget 0, no_estimate 1" in split
    assert (
        "| overall | 9 | 3 (33.3%) | 3 (33.3%) | 3 (33.3%) | "
        "over_budget 1, no_estimate 1, server_failed 1 |"
    ) in split

    # Six samples have ground truth: phone 9, server 17, final 14 (phone except the two
    # server scans) of 21 known objects, so (17 - 14) / 21 = 14.3% is given up.
    accuracy = _section(text, "Accuracy cost")
    overall = next(line for line in accuracy.splitlines() if line.startswith("| overall |"))
    assert overall.startswith("| overall | 6 | 9 of 21 | 17 of 21 | 14 of 21 | 14.3% | [")

    # Three scans have both round-trip values; two reached the server unpredicted.
    prediction = _section(text, "Round-trip prediction error")
    overall = next(line for line in prediction.splitlines() if line.startswith("| overall |"))
    assert overall.startswith("| overall | 3 |")
    assert overall.endswith("| 2 |")

    for name in FIGURE_FILES:
        assert (tmp_path / name).stat().st_size > 0


def test_run_twice_gives_identical_markdown(postgres_engine: Engine, tmp_path: Path) -> None:
    windows = tmp_path / "windows.csv"
    _write_windows(windows)
    _insert_scans(postgres_engine)

    run(postgres_engine, windows, tmp_path, resamples=RESAMPLES)
    first = (tmp_path / REPORT_FILE).read_bytes()
    run(postgres_engine, windows, tmp_path, resamples=RESAMPLES)

    assert (tmp_path / REPORT_FILE).read_bytes() == first


def test_run_with_a_bad_windows_file_leaves_the_directory_empty(
    postgres_engine: Engine, tmp_path: Path
) -> None:
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    windows = tmp_path / "windows.csv"
    windows.write_text("label,start,end\nwifi,2026-12-07T19:00:00,2026-12-07T20:00:00+00:00\n")
    _insert_scans(postgres_engine)

    with pytest.raises(ValueError, match="bad time"):
        run(postgres_engine, windows, out_dir, resamples=RESAMPLES)

    assert list(out_dir.iterdir()) == []


def test_run_on_an_empty_table_writes_no_data_findings(
    postgres_engine: Engine, tmp_path: Path
) -> None:
    windows = tmp_path / "windows.csv"
    _write_windows(windows)

    run(postgres_engine, windows, tmp_path, resamples=RESAMPLES)

    text = (tmp_path / REPORT_FILE).read_text()
    assert "no data: no scans fall inside any window." in text
    assert "Analysed scans: 0. Excluded scans (recorded outside every window): 0." in text
    for name in FIGURE_FILES:
        assert (tmp_path / name).exists()


def test_a_window_without_scans_still_has_a_no_data_row(
    postgres_engine: Engine, tmp_path: Path
) -> None:
    windows = tmp_path / "windows.csv"
    windows.write_text(
        "label,start,end\n"
        "wifi,2026-12-07T19:00:00+00:00,2026-12-07T20:00:00+00:00\n"
        "idle,2026-12-07T22:00:00+00:00,2026-12-07T23:00:00+00:00\n"
    )
    _insert_scans(postgres_engine)

    run(postgres_engine, windows, tmp_path, resamples=RESAMPLES)

    text = (tmp_path / REPORT_FILE).read_text()
    for heading in ("Path split", "Accuracy cost", "Server work saved"):
        rows = _section(text, heading).splitlines()
        idle = next(line for line in rows if line.startswith("| idle |"))
        assert "no data" in idle


def test_calibration_scans_only_reach_the_calibration_section(
    postgres_engine: Engine, tmp_path: Path
) -> None:
    windows = tmp_path / "windows.csv"
    _write_windows(windows)
    _insert_scans(postgres_engine)
    before_dir, after_dir = tmp_path / "before", tmp_path / "after"
    before_dir.mkdir()
    after_dir.mkdir()
    run(postgres_engine, windows, before_dir, resamples=RESAMPLES)

    calibration = {"photo_source": "calibration", "other_path_recorded": True}
    with Session(postgres_engine) as session:
        session.add_all(
            [
                # inside a window: still not labelled as a window scan
                _scan(
                    _at(19, 30),
                    sample_image_id=7,
                    phone_found=1,
                    server_found=3,
                    known_objects=4,
                    **calibration,
                ),
                _scan(
                    _at(20, 30),
                    path="server",
                    reason="fits",
                    budget_ms=400.0,
                    sample_image_id=8,
                    phone_found=2,
                    server_found=2,
                    known_objects=4,
                    server_round_trip_ms=900.0,
                    server_compute_ms=500.0,
                    **calibration,
                ),
                # outside every window: not counted as excluded
                _scan(
                    _at(23, 0),
                    sample_image_id=9,
                    phone_found=0,
                    server_found=1,
                    known_objects=2,
                    **calibration,
                ),
                # no server run, and no known objects: unusable
                _scan(
                    _at(19, 40),
                    sample_image_id=10,
                    phone_found=1,
                    known_objects=3,
                    photo_source="calibration",
                ),
                _scan(
                    _at(19, 45),
                    sample_image_id=11,
                    phone_found=0,
                    server_found=0,
                    known_objects=0,
                    **calibration,
                ),
            ]
        )
        session.commit()
    run(postgres_engine, windows, after_dir, resamples=RESAMPLES)

    before = (before_dir / REPORT_FILE).read_text()
    after = (after_dir / REPORT_FILE).read_text()
    heading = "Calibration accuracy"
    assert "no data: no usable calibration scans." in _section(before, heading)
    # Phone found 1 + 2 + 0 = 3 and server found 3 + 2 + 1 = 6, of 4 + 4 + 2 = 10 known.
    section = _section(after, heading)
    assert "Calibration scans used: 3." in section
    assert "| phone | 3 of 10 | 30.0% | [" in section
    assert "| server | 6 of 10 | 60.0% | [" in section
    assert after.replace(section, "") == before.replace(_section(before, heading), "")
