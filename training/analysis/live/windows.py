"""Load, validate and apply the live-evaluation condition time windows."""

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from analysis.live.metrics import OVERALL

HEADER = ["label", "start", "end"]
CONDITION_COLUMN = "condition"
RECORDED_AT_COLUMN = "recorded_at"


@dataclass(frozen=True)
class Window:
    """A labelled time span, inclusive at `start` and exclusive at `end`."""

    label: str
    start: datetime
    end: datetime
    row: int


def _parse_time(text: str) -> datetime:
    """Parse an ISO 8601 time that carries a UTC offset."""
    parsed = datetime.fromisoformat(text.strip())
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("no UTC offset")
    return parsed


def load_windows(path: Path) -> list[Window]:
    """Read the windows file, raising one ValueError naming every bad entry."""
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != HEADER:
            raise ValueError(f"{path}: header must be {','.join(HEADER)}")
        rows = list(reader)

    windows: list[Window] = []
    problems: list[str] = []
    for number, row in enumerate(rows, start=1):
        label = (row["label"] or "").strip()
        if label in ("", OVERALL):
            problems.append(f"row {number}: label must not be empty or '{OVERALL}'")
            continue
        try:
            start = _parse_time(row["start"] or "")
            end = _parse_time(row["end"] or "")
        except ValueError as error:
            problems.append(
                f"row {number} ({label}): bad time, needs ISO 8601 with offset ({error})"
            )
            continue
        if end <= start:
            problems.append(f"row {number} ({label}): ends at or before its start")
            continue
        windows.append(Window(label, start, end, number))

    for index, first in enumerate(windows):
        for second in windows[index + 1 :]:
            if first.start < second.end and second.start < first.end:
                problems.append(
                    f"row {second.row} ({second.label}): overlaps row {first.row} ({first.label})"
                )
    if problems:
        raise ValueError(f"{path}: invalid windows:\n" + "\n".join(problems))
    return windows


def label_scans(df: pd.DataFrame, windows: list[Window]) -> tuple[pd.DataFrame, int]:
    """Add a `condition` column and drop scans outside every window.

    Returns the labelled frame and the number of excluded scans.
    """
    condition = pd.Series(pd.NA, index=df.index, dtype="object")
    recorded_at = df[RECORDED_AT_COLUMN]
    for window in windows:
        inside = (recorded_at >= window.start) & (recorded_at < window.end)
        condition[inside] = window.label
    keep = condition.notna()
    labelled = df.loc[keep].copy()
    labelled[CONDITION_COLUMN] = condition[keep]
    return labelled, int((~keep).sum())
