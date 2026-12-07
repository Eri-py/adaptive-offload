"""Tests for the findings text."""

from datetime import UTC, datetime

import pandas as pd

from analysis.live.figures import FIGURE_FILES
from analysis.live.metrics import calibration_accuracy, compute_metrics, split_calibration
from analysis.live.report import build_report
from analysis.live.windows import Window
from tests.analysis.live.test_figures import _full_frame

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


def test_report_states_definitions_and_sample_counts() -> None:
    text = _report(_full_frame().assign(server_compute_ms=40.0))

    assert "Samples must be scanned with" in text
    assert "samples without the other path" in text
    assert "Avoided = every scan whose answer came from the phone" in text
    assert "40.0 ms (n=5)" in _section_after(text, "## Server work saved")


def _section_after(text: str, heading: str) -> str:
    return text.partition(heading)[2].split("\n## ", 1)[0]


def test_report_has_a_calibration_section_with_its_own_numbers() -> None:
    calibration_rows = pd.DataFrame(
        [
            {
                "photo_source": "calibration",
                "phone_found": 1,
                "server_found": 3,
                "known_objects": 4,
            },
            {
                "photo_source": "calibration",
                "phone_found": 2,
                "server_found": 2,
                "known_objects": 4,
            },
        ]
    )
    calibration = calibration_accuracy(split_calibration(calibration_rows)[0], resamples=RESAMPLES)
    df = _full_frame()
    metrics = compute_metrics(df, resamples=RESAMPLES)

    text = build_report(WINDOWS, metrics, analysed=len(df), excluded=0, calibration=calibration)

    assert "## Calibration accuracy" in text
    assert "Calibration scans used: 2." in text
    assert "| phone | 3 of 8 | 37.5% | [" in text
    assert "| server | 5 of 8 | 62.5% | [" in text


def test_report_says_no_data_for_calibration_when_there_is_none() -> None:
    text = _report(_full_frame())

    assert "## Calibration accuracy" in text
    assert "no data: no usable calibration scans." in text
