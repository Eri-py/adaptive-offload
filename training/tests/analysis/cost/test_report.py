"""Tests for the server cost curve report and figure."""

import re
from pathlib import Path

from analysis.cost.curve import TOLERANCES, CostCurve
from analysis.cost.report import (
    COMMAND,
    FIGURE_FILE,
    REPORT_FILE,
    build_report,
    render_figure,
    save_figure,
)
from tests.analysis.cost.test_curve import curve


def _table_rows(text: str) -> list[list[str]]:
    section = text.split("## Curve")[1].split("## Baselines")[0]
    lines = [r for r in section.splitlines() if r.startswith("| ") and "---" not in r]
    return [[cell.strip() for cell in line.split("|")[1:-1]] for line in lines[1:]]


def test_every_section_heading_is_present() -> None:
    text = build_report(curve())
    for heading in ("# Server cost curve", "## Setup", "## Curve", "## Baselines", "## Regenerate"):
        assert heading in text
    assert COMMAND in text
    assert FIGURE_FILE in text


def test_one_table_row_per_tolerance_with_its_threshold() -> None:
    result: CostCurve = curve()
    rows = _table_rows(build_report(result))
    assert len(rows) == len(TOLERANCES)
    for cells, row in zip(rows, result.rows, strict=True):
        assert cells[0] == f"{row.tolerance:.2f}"
        assert cells[1] == f"{row.threshold:.4f}"
        assert cells[5] == f"{row.gflops_avoided:,.0f}"
        assert "%" in cells[7]


def test_setup_says_the_shipped_threshold_is_unchanged_at_full_precision() -> None:
    built = curve()
    shipped = built.rows[0].threshold
    text = build_report(built)
    assert f"shipped threshold ({shipped!r}) is the 0.01 row and is unchanged" in text
    assert "MISMATCH" not in text


def test_setup_states_a_shipped_threshold_that_is_not_the_first_row() -> None:
    built = curve(shipped_threshold=0.123456789)
    text = build_report(built)
    row_threshold = built.rows[0].threshold
    assert (
        f"MISMATCH: the app's shipped threshold (0.123456789) is not the "
        f"0.01 row's ({row_threshold!r})" in text
    )
    assert "is unchanged" not in text


def test_both_intervals_in_a_row_use_the_same_style() -> None:
    cells = _table_rows(build_report(curve()))[0]
    for cell in (cells[3], cells[7]):
        assert re.fullmatch(r"-?[\d.]+% \(-?[\d.]+-[\d.]+%\)", cell)


def test_baselines_are_listed() -> None:
    text = build_report(curve())
    assert "Always phone, test accuracy" in text
    assert "Always server, test accuracy" in text
    assert "Always server, calibration objects found: 85.0%" in text
    assert "GFLOPs per image" in text


def test_figure_draws_both_lines_and_marks_the_shipped_point(tmp_path: Path) -> None:
    figure = render_figure(curve())
    ax = figure.axes[0]
    assert "Random keep" in [line.get_label() for line in ax.get_lines()]
    assert [t.get_text() for t in ax.texts] == ["shipped"]
    path = tmp_path / FIGURE_FILE
    save_figure(figure, path)
    assert path.read_bytes().startswith(b"\x89PNG")


def test_two_renders_are_byte_identical(tmp_path: Path) -> None:
    pngs, texts = [], []
    for name in ("a", "b"):
        result = curve()
        texts.append(build_report(result))
        path = tmp_path / f"{name}.png"
        save_figure(render_figure(result), path)
        pngs.append(path.read_bytes())
    assert texts[0] == texts[1]
    assert pngs[0] == pngs[1]


def test_report_file_name() -> None:
    assert REPORT_FILE == "server-cost-curve.md"
    assert FIGURE_FILE == "server-cost-curve.png"
