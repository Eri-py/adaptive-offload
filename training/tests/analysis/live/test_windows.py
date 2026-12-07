from pathlib import Path

import pandas as pd
import pytest

from analysis.live.windows import label_scans, load_windows

HEADER = "label,start,end\n"
WIFI = "wifi,2026-12-07T14:00:00-05:00,2026-12-07T14:10:00-05:00\n"
LTE = "lte,2026-12-07T14:10:00-05:00,2026-12-07T14:20:00-05:00\n"


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "windows.csv"
    path.write_text(HEADER + body)
    return path


def _scans(*times: str) -> pd.DataFrame:
    return pd.DataFrame({"recorded_at": pd.to_datetime(list(times), utc=True)})


def test_label_inside_window_and_boundaries(tmp_path: Path) -> None:
    windows = load_windows(_write(tmp_path, WIFI + LTE))
    df = _scans(
        "2026-12-07T19:00:00Z",  # wifi start: inclusive
        "2026-12-07T19:05:00Z",  # inside wifi
        "2026-12-07T19:10:00Z",  # wifi end == lte start: lte
        "2026-12-07T19:20:00Z",  # lte end: exclusive
    )
    labelled, excluded = label_scans(df, windows)
    assert list(labelled["condition"]) == ["wifi", "wifi", "lte"]
    assert excluded == 1


def test_excludes_scans_outside_every_window(tmp_path: Path) -> None:
    windows = load_windows(_write(tmp_path, WIFI))
    df = _scans("2026-12-07T18:59:59Z", "2026-12-07T19:05:00Z", "2026-12-07T20:00:00Z")
    labelled, excluded = label_scans(df, windows)
    assert len(labelled) == 1
    assert excluded == 2


def test_header_only_file_excludes_everything(tmp_path: Path) -> None:
    windows = load_windows(_write(tmp_path, ""))
    assert windows == []
    labelled, excluded = label_scans(_scans("2026-12-07T19:05:00Z"), windows)
    assert labelled.empty
    assert excluded == 1


def test_errors_name_every_bad_row(tmp_path: Path) -> None:
    body = (
        WIFI
        + "dup,2026-12-07T14:05:00-05:00,2026-12-07T14:08:00-05:00\n"
        + "rev,2026-12-07T15:00:00-05:00,2026-12-07T14:50:00-05:00\n"
        + "naive,2026-12-07T16:00:00,2026-12-07T16:10:00-05:00\n"
    )
    with pytest.raises(ValueError) as error:
        load_windows(_write(tmp_path, body))
    message = str(error.value)
    assert "row 2 (dup): overlaps row 1 (wifi)" in message
    assert "row 3 (rev): ends at or before its start" in message
    assert "row 4 (naive)" in message


def test_empty_or_overall_labels_are_rejected(tmp_path: Path) -> None:
    body = (
        ",2026-12-07T14:00:00-05:00,2026-12-07T14:10:00-05:00\n"
        "overall,2026-12-07T14:10:00-05:00,2026-12-07T14:20:00-05:00\n"
    )
    with pytest.raises(ValueError) as error:
        load_windows(_write(tmp_path, body))
    message = str(error.value)
    assert "row 1: label must not be empty or 'overall'" in message
    assert "row 2: label must not be empty or 'overall'" in message
