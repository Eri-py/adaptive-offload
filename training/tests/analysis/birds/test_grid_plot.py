"""Tests for `analysis.birds.grid_plot` on synthetic input."""

from __future__ import annotations

import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import to_rgba
from matplotlib.patches import Rectangle

from analysis.birds.grid_plot import (
    VERDICT_COLORS,
    GridCell,
    GridData,
    Verdict,
    build_grid_figure,
    classify_verdict,
    plot_verdict_grid,
)

_BUDGETS = [50.0, 100.0, 200.0, 400.0]
_NETWORKS = ["good", "medium", "poor"]
_LOCAL = [5.9, 20.0, 50.0]
_VERDICTS = list(Verdict)
_BANDS = ["everything", "local only", "offload but no escalation"]


def _grid() -> GridData:
    cells = {}
    for i, (b, n, c) in enumerate((b, n, c) for b in _BUDGETS for n in _NETWORKS for c in _LOCAL):
        cells[(b, n, c)] = GridCell(_VERDICTS[i % 3], _BANDS[i % 3])
    return GridData(_BUDGETS, _NETWORKS, _LOCAL, cells)


def test_classify_verdict_from_interval() -> None:
    assert classify_verdict(0.001, 0.01) is Verdict.USEFUL
    assert classify_verdict(-0.01, -0.001) is Verdict.CASCADE_WORSE
    assert classify_verdict(-0.0007, 0.001) is Verdict.NOT_USEFUL
    assert classify_verdict(0.0, 0.0) is Verdict.NOT_USEFUL


def test_figure_has_36_cells_with_verdict_colours_and_band_labels() -> None:
    grid = _grid()
    fig = build_grid_figure(grid)
    ax = fig.axes[0]
    assert len(grid.cells) == 36
    assert len(ax.patches) == 36
    assert {p.get_facecolor() for p in ax.patches} == {to_rgba(c) for c in VERDICT_COLORS.values()}
    for patch, text in zip(ax.patches, ax.texts, strict=True):
        assert isinstance(patch, Rectangle)
        j, i = int(patch.get_x()), int(patch.get_y())
        cell = grid.cells[(_BUDGETS[i // 3], _NETWORKS[i % 3], _LOCAL[j])]
        assert text.get_text() == cell.band
        assert patch.get_facecolor() == to_rgba(VERDICT_COLORS[cell.verdict])
    legend = ax.get_legend()
    assert legend is not None
    assert [t.get_text() for t in legend.get_texts()] == [v.value for v in Verdict]
    plt.close(fig)


def test_missing_cell_is_rejected() -> None:
    grid = _grid()
    del grid.cells[(50.0, "good", 5.9)]
    try:
        build_grid_figure(grid)
    except ValueError as exc:
        assert "missing" in str(exc)
    else:
        raise AssertionError("an incomplete grid should be rejected")


def test_png_is_written() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "nested" / "grid.png"
        plot_verdict_grid(_grid(), path)
        assert path.stat().st_size > 0
