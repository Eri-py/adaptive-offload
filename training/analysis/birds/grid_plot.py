"""Verdict grid for the birds cascade: one cell per budget x network x local cost.

Rows are budget x network, columns are local cost. The fill is the cascade's verdict against
budget-only, and the band name is written in each cell. Takes plain data (`GridData`); no router
or database import, so it is testable with synthetic input.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # non-interactive backend: this module only ever saves a file

import matplotlib.pyplot as plt  # noqa: E402 (must follow matplotlib.use)
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402


class Verdict(Enum):
    """The cascade against budget-only, from the 95% bootstrap interval of the on-time
    accuracy difference."""

    USEFUL = "useful"
    NOT_USEFUL = "not useful"
    CASCADE_WORSE = "not useful (cascade worse)"


# Okabe-Ito, matching boundary_plot.py.
VERDICT_COLORS = {
    Verdict.USEFUL: "#009E73",
    Verdict.NOT_USEFUL: "#E69F00",
    Verdict.CASCADE_WORSE: "#56B4E9",
}


def classify_verdict(ci_low: float, ci_high: float) -> Verdict:
    """Useful when the interval lies entirely above zero, worse when entirely below, else not
    useful (it straddles or touches zero)."""
    if ci_low > 0:
        return Verdict.USEFUL
    if ci_high < 0:
        return Verdict.CASCADE_WORSE
    return Verdict.NOT_USEFUL


@dataclass(frozen=True)
class GridCell:
    """One cell's verdict and the band name written in it."""

    verdict: Verdict
    band: str


@dataclass(frozen=True)
class GridData:
    """`cells[(budget_ms, network, local_ms)]` holds every cell of budgets x networks x
    local_ms. Rows are drawn budget-major, in the order given."""

    budgets_ms: Sequence[float]
    networks: Sequence[str]
    local_ms: Sequence[float]
    cells: dict[tuple[float, str, float], GridCell]


def _row_keys(grid: GridData) -> list[tuple[float, str]]:
    return [(b, n) for b in grid.budgets_ms for n in grid.networks]


def build_grid_figure(grid: GridData) -> Figure:
    """The verdict heatmap with a legend. Raises if any cell is missing."""
    rows = _row_keys(grid)
    missing = [(b, n, c) for b, n in rows for c in grid.local_ms if (b, n, c) not in grid.cells]
    if missing:
        raise ValueError(f"grid is missing {len(missing)} cells, first {missing[0]}")

    fig, ax = plt.subplots(figsize=(2 + 2.2 * len(grid.local_ms), 0.45 * len(rows) + 2.5))
    for i, (budget, network) in enumerate(rows):
        for j, local in enumerate(grid.local_ms):
            cell = grid.cells[(budget, network, local)]
            ax.add_patch(
                Rectangle(
                    (j, i),
                    1,
                    1,
                    facecolor=VERDICT_COLORS[cell.verdict],
                    edgecolor="white",
                    linewidth=1.5,
                )
            )
            ax.text(j + 0.5, i + 0.5, cell.band, ha="center", va="center", fontsize=8)

    ax.set_xlim(0, len(grid.local_ms))
    ax.set_ylim(len(rows), 0)
    ax.set_xticks([j + 0.5 for j in range(len(grid.local_ms))])
    ax.set_xticklabels([f"{c:g} ms" for c in grid.local_ms])
    ax.set_yticks([i + 0.5 for i in range(len(rows))])
    ax.set_yticklabels([f"{b:g} ms, {n}" for b, n in rows])
    ax.xaxis.tick_top()
    ax.xaxis.set_label_position("top")
    ax.set_xlabel("Local cost")
    ax.set_ylabel("Budget, network")
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)

    handles = [Patch(facecolor=c, label=v.value) for v, c in VERDICT_COLORS.items()]
    ax.legend(
        handles=handles,
        title="Cascade vs budget-only",
        loc="upper center",
        bbox_to_anchor=(0.5, -0.02),
        ncol=len(handles),
        frameon=False,
    )
    fig.suptitle("Cascade verdict in each reported cell")
    fig.tight_layout()
    return fig


def plot_verdict_grid(grid: GridData, output_path: str | Path) -> None:
    """Write the verdict grid to `output_path` as a PNG, creating parent directories."""
    fig = build_grid_figure(grid)
    resolved_path = Path(output_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(resolved_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
