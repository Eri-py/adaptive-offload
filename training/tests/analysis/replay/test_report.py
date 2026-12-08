"""Tests for the cascade-replay report and figure."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from analysis.replay.replay import (
    BUDGETS_MS,
    SKIPPED_REASON,
    ReplayResults,
    RoundTripModel,
    compute_replay,
)
from analysis.replay.report import (
    FIGURE_FILE,
    NO_BUDGET,
    REPORT_FILE,
    build_report,
    render_figure,
    save_figure,
)

RESAMPLES = 50
FIRST, LAST = "2026-11-01T10:00:00", "2026-11-20T18:00:00"
MODEL = RoundTripModel(intercept_ms=50.0, ping_ms=1.0, upload_kb=0.5, idle_s=2.0)


def _scans(count: int = 50) -> pd.DataFrame:
    rng = np.random.default_rng(3)
    return pd.DataFrame(
        {
            "image_score": rng.uniform(0, 1, count),
            "threshold": 0.5,
            "phone_ms": rng.uniform(60, 200, count),
            "predicted_round_trip_ms": rng.uniform(100, 400, count),
            "server_round_trip_ms": rng.uniform(100, 500, count),
            "phone_found": rng.integers(0, 3, count).astype(float),
            "server_found": rng.integers(2, 5, count).astype(float),
            "known_objects": 4.0,
            "ping_ms": 50.0,
            "payload_bytes": 100_000.0,
            "idle_ms": 2_000.0,
        }
    )


def _results(model: RoundTripModel | None = MODEL) -> ReplayResults:
    return compute_replay(_scans(), model, RESAMPLES)


def test_every_section_heading_is_present() -> None:
    text = build_report(_results(), FIRST, LAST)
    for heading in (
        "## Scans",
        "## Replay by budget",
        "## Baselines",
        "## Estimator comparison on held-out scans",
        "## Caveats",
        "## Regenerate",
    ):
        assert heading in text
    assert FIRST in text and LAST in text


def test_one_row_per_budget_with_no_budget_last() -> None:
    text = build_report(_results(), FIRST, LAST)
    section = text.split("## Replay by budget")[1].split("## Baselines")[0]
    rows = [line for line in section.splitlines() if line.startswith("| ") and "---" not in line]
    body = rows[1:]  # drop the header
    assert len(body) == len(BUDGETS_MS)
    assert body[-1].startswith(f"| {NO_BUDGET} ")
    assert body[0].startswith("| 300 ms ")
    assert "—" in body[-1]  # no budget has no budget-met value


def test_caveats_appear() -> None:
    text = build_report(_results(), FIRST, LAST)
    assert "every unsure scan was offloaded" in text
    assert "Under a budget, fewer real round trips would have fed the estimate." in text
    assert "one network" in text
    assert "other 80%" in text


def test_comparison_lists_both_estimators() -> None:
    text = build_report(_results(), FIRST, LAST)
    assert "### Recorded estimate (ping + allowance)" in text
    assert "### Fitted model" in text


def test_skipped_comparison_shows_its_reason() -> None:
    text = build_report(_results(None), FIRST, LAST)
    assert f"Skipped: {SKIPPED_REASON}." in text
    assert "### Fitted model" not in text


def test_figure_renders_and_saves_png(tmp_path: Path) -> None:
    path = tmp_path / FIGURE_FILE
    save_figure(render_figure(_results()), path)
    assert path.read_bytes().startswith(b"\x89PNG")


def test_two_renders_are_byte_identical(tmp_path: Path) -> None:
    pngs = []
    texts = []
    for name in ("a", "b"):
        results = _results()
        texts.append(build_report(results, FIRST, LAST))
        path = tmp_path / f"{name}.png"
        save_figure(render_figure(results), path)
        pngs.append(path.read_bytes())
    assert texts[0] == texts[1]
    assert pngs[0] == pngs[1]


def test_report_file_name() -> None:
    assert REPORT_FILE == "cascade-replay.md"
    assert FIGURE_FILE == "cascade-replay.png"


@pytest.mark.parametrize("model", [MODEL, None])
def test_report_ends_with_regenerate_command(model: RoundTripModel | None) -> None:
    assert "python -m analysis.replay.run" in build_report(_results(model), FIRST, LAST)


def test_figure_draws_the_always_server_budget_met_line() -> None:
    labels = [line.get_label() for line in render_figure(_results()).axes[0].get_lines()]
    assert "Always server: budget met" in labels


def test_tables_have_the_on_time_column_with_a_dash_for_no_budget() -> None:
    text = build_report(_results(), FIRST, LAST)
    assert text.count("| On-time found |") == 3  # replay table and both comparison tables
    section = text.split("## Replay by budget")[1].split("## Baselines")[0]
    body = [r for r in section.splitlines() if r.startswith("| ") and "---" not in r][1:]
    cells = [c.strip() for c in body[-1].split("|")[1:-1]]
    assert cells[4] == "—"
    assert "%" in body[0].split("|")[5]


def test_baseline_table_lists_on_time_found_for_both_policies() -> None:
    text = build_report(_results(), FIRST, LAST)
    assert "| Budget | Server budget met | Server on-time found | Phone on-time found |" in text


def test_report_defines_on_time_found_and_the_server_wait() -> None:
    text = build_report(_results(), FIRST, LAST)
    assert "an answer that misses the budget finds nothing" in text
    assert "The always-server wait is its round trip alone, with no phone run in it." in text


def test_figure_plots_the_on_time_values() -> None:
    results = _results()
    lines = {line.get_label(): line for line in render_figure(results).axes[0].get_lines()}
    better = [
        100 * max(p.share, s.share)
        for p, s in zip(
            results.always_phone.on_time, results.always_server.baseline.on_time, strict=True
        )
    ]
    assert np.asarray(lines["Better baseline: on-time found"].get_ydata()) == pytest.approx(better)
    budgeted = [row for row in results.budgets if row.budget_ms is not None]
    expected = [100 * (row.on_time_found or 0.0) for row in budgeted]
    assert np.asarray(lines["On-time found"].get_ydata()) == pytest.approx(expected)
