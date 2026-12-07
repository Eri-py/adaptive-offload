"""The live-evaluation figures.

`render_figures` builds every matplotlib figure in memory from the labelled scan
frame and its `LiveMetrics`; `save_figures` writes them as PNGs. A panel or group
with no data shows the text "no data" instead of staying blank.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # non-interactive backend: this module only ever saves files

import matplotlib.pyplot as plt  # noqa: E402 (must follow matplotlib.use)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from analysis.live.metrics import (  # noqa: E402
    ALL_PATHS,
    OVERALL,
    PATHS,
    STAGE_COLUMNS,
    LiveMetrics,
)

PATH_SPLIT_FILE = "live-evaluation-path-split.png"
LATENCY_FILE = "live-evaluation-latency.png"
PHONE_STAGES_FILE = "live-evaluation-phone-stages.png"
ACCURACY_FILE = "live-evaluation-accuracy.png"
ROUND_TRIP_FILE = "live-evaluation-round-trip.png"
FIGURE_FILES = (PATH_SPLIT_FILE, LATENCY_FILE, PHONE_STAGES_FILE, ACCURACY_FILE, ROUND_TRIP_FILE)

NO_DATA = "no data"
PNG_METADATA = {"Software": None}  # keeps the matplotlib version out of the file
PATH_COLOURS = {"phone": "#1b9e77", "server": "#d95f02", "phone_kept": "#7570b3"}
KEPT_ALPHAS = {"over_budget": 1.0, "no_estimate": 0.7, "server_failed": 0.45}
STAGE_COLOURS = ("#4c78a8", "#f58518", "#54a24b", "#b279a2")
PHONE_COLOUR, SERVER_COLOUR = "#1b9e77", "#d95f02"
CONDITION_COLOURS = ("#4c78a8", "#e45756", "#54a24b", "#b279a2", "#f58518", "#72b7b2")


def _no_data(ax: Axes) -> None:
    ax.text(0.5, 0.5, NO_DATA, ha="center", va="center", transform=ax.transAxes, color="gray")
    ax.set_xticks([])
    ax.set_yticks([])


def _mark_empty_group(ax: Axes, x: float, y: float = 0.0) -> None:
    ax.text(x, y, NO_DATA, ha="center", va="bottom", color="gray", fontsize=8)


def _groups(metrics: LiveMetrics) -> list[str]:
    return [*metrics.conditions, OVERALL]


def _path_split_figure(metrics: LiveMetrics) -> Figure:
    figure, ax = plt.subplots(figsize=(7, 4.5))
    groups = _groups(metrics)
    if all(metrics.path_split[g] is None for g in groups):
        _no_data(ax)
        ax.set_title("Where scans were answered")
        return figure
    for x, group in enumerate(groups):
        split = metrics.path_split[group]
        if split is None:
            _mark_empty_group(ax, x)
            continue
        bottom = 0.0
        for path in ("phone", "server"):
            share = split.shares[path]
            ax.bar(x, share, bottom=bottom, color=PATH_COLOURS[path], label=path)
            bottom += share
        kept_other = split.counts["phone_kept"] - sum(split.kept_by_reason.values())
        segments = {**split.kept_by_reason, "other": kept_other}
        for reason, count in segments.items():
            share = count / split.n
            ax.bar(
                x,
                share,
                bottom=bottom,
                color=PATH_COLOURS["phone_kept"],
                alpha=KEPT_ALPHAS.get(reason, 0.25),
                label=f"phone_kept: {reason}",
            )
            bottom += share
    handles, labels = ax.get_legend_handles_labels()
    unique = dict(zip(labels, handles, strict=False))
    ax.legend(
        unique.values(), unique.keys(), fontsize=8, loc="center left", bbox_to_anchor=(1, 0.5)
    )
    ax.set_xticks(range(len(groups)))
    labels_with_n = []
    for group in groups:
        split = metrics.path_split[group]
        labels_with_n.append(group if split is None else f"{group}\n(n={split.n})")
    ax.set_xticklabels(labels_with_n)
    ax.set_ylabel("share of scans")
    ax.set_ylim(0, 1)
    ax.set_title("Where scans were answered")
    figure.tight_layout()
    return figure


def _latency_figure(df: pd.DataFrame, metrics: LiveMetrics) -> Figure:
    figure, ax = plt.subplots(figsize=(7, 4.5))
    overall = metrics.latency[OVERALL][ALL_PATHS]
    if overall is None:
        _no_data(ax)
        ax.set_title("Total wait per scan")
        return figure
    for x, condition in enumerate(metrics.conditions):
        group = df[df["condition"] == condition]
        if len(group) == 0:
            _mark_empty_group(ax, x)
            continue
        offsets = np.linspace(-0.3, 0.3, len(group)) if len(group) > 1 else np.zeros(1)
        waits = pd.to_numeric(group["total_wait_ms"], errors="coerce").to_numpy(dtype=np.float64)
        budgets = pd.to_numeric(group["budget_ms"], errors="coerce").to_numpy(dtype=np.float64)
        for path in PATHS:
            mask = (group["path"] == path).to_numpy()
            if mask.any():
                ax.scatter(
                    x + offsets[mask], waits[mask], s=14, color=PATH_COLOURS[path], label=path
                )
        has_budget = ~np.isnan(budgets)
        ax.scatter(
            x + offsets[has_budget],
            budgets[has_budget],
            marker="_",
            s=60,
            color="black",
            label="scan budget",
        )
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(dict(zip(labels, handles, strict=False)).values(), dict.fromkeys(labels), fontsize=8)
    ax.set_xticks(range(len(metrics.conditions)))
    ax.set_xticklabels(metrics.conditions)
    ax.set_ylabel("total wait (ms)")
    if overall.budget_met_share is None:
        met = f"{NO_DATA} on budget met"
    else:
        met = f"budget met {overall.budget_met_share:.0%} of {overall.budget_n} scans"
    ax.set_title(f"Total wait per scan ({met})")
    figure.tight_layout()
    return figure


def _phone_stages_figure(metrics: LiveMetrics) -> Figure:
    figure, ax = plt.subplots(figsize=(7, 4.5))
    groups = _groups(metrics)
    stats = {g: metrics.latency[g][ALL_PATHS] for g in groups}
    if all(s is None for s in stats.values()):
        _no_data(ax)
        ax.set_title("Median phone time by stage")
        return figure
    bottoms = np.zeros(len(groups))
    for colour, stage in zip(STAGE_COLOURS, STAGE_COLUMNS, strict=False):
        heights = np.array(
            [
                0.0 if s is None else float(np.nan_to_num(s.stage_median_ms[stage]))
                for s in stats.values()
            ]
        )
        ax.bar(range(len(groups)), heights, bottom=bottoms, color=colour, label=stage)
        bottoms += heights
    for x, group in enumerate(groups):
        if stats[group] is None:
            _mark_empty_group(ax, x)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels(groups)
    ax.set_ylabel("median time (ms)")
    ax.set_title("Median phone time by stage")
    ax.legend(fontsize=8)
    figure.tight_layout()
    return figure


def _accuracy_figure(metrics: LiveMetrics) -> Figure:
    figure, ax = plt.subplots(figsize=(7, 4.5))
    groups = _groups(metrics)
    costs = {g: metrics.accuracy_cost[g] for g in groups}
    if all(c is None for c in costs.values()):
        _no_data(ax)
        ax.set_title("Objects found of known: phone vs. server")
        return figure
    width = 0.38
    for x, group in enumerate(groups):
        cost = costs[group]
        if cost is None or cost.known_objects == 0:
            _mark_empty_group(ax, x)
            continue
        phone = cost.phone_found / cost.known_objects
        server = cost.server_found / cost.known_objects
        ax.bar(x - width / 2, phone, width, color=PHONE_COLOUR, label="phone")
        ax.bar(x + width / 2, server, width, color=SERVER_COLOUR, label="server")
        ax.text(x, max(phone, server), f"n={cost.n}", ha="center", va="bottom", fontsize=8)
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(dict(zip(labels, handles, strict=False)).values(), dict.fromkeys(labels), fontsize=8)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels(groups)
    ax.set_ylabel("found / known objects")
    ax.set_ylim(0, 1.15)
    ax.set_title("Objects found of known: phone vs. server")
    figure.tight_layout()
    return figure


def _round_trip_figure(df: pd.DataFrame, metrics: LiveMetrics) -> Figure:
    figure, ax = plt.subplots(figsize=(5.5, 5.5))
    both = df[df["server_round_trip_ms"].notna() & df["predicted_round_trip_ms"].notna()]
    if len(both) == 0:
        _no_data(ax)
        ax.set_title("Predicted vs. measured round trip")
        return figure
    top = 0.0
    for index, condition in enumerate(metrics.conditions):
        group = both[both["condition"] == condition]
        colour = CONDITION_COLOURS[index % len(CONDITION_COLOURS)]
        if len(group) == 0:
            ax.scatter([], [], color=colour, label=f"{condition}: {NO_DATA}")
            continue
        predicted = pd.to_numeric(group["predicted_round_trip_ms"]).to_numpy(dtype=np.float64)
        measured = pd.to_numeric(group["server_round_trip_ms"]).to_numpy(dtype=np.float64)
        top = max(top, float(predicted.max()), float(measured.max()))
        ax.scatter(predicted, measured, s=16, color=colour, label=condition)
    ax.plot([0, top], [0, top], color="gray", linestyle="--", label="y = x")
    ax.set_xlabel("predicted round trip (ms)")
    ax.set_ylabel("measured round trip (ms)")
    ax.set_title("Predicted vs. measured round trip")
    ax.legend(fontsize=8)
    figure.tight_layout()
    return figure


def render_figures(df: pd.DataFrame, metrics: LiveMetrics) -> dict[str, Figure]:
    """Build every figure in memory, keyed by output file name."""
    return {
        PATH_SPLIT_FILE: _path_split_figure(metrics),
        LATENCY_FILE: _latency_figure(df, metrics),
        PHONE_STAGES_FILE: _phone_stages_figure(metrics),
        ACCURACY_FILE: _accuracy_figure(metrics),
        ROUND_TRIP_FILE: _round_trip_figure(df, metrics),
    }


def save_figures(figures: dict[str, Figure], out_dir: Path) -> None:
    """Write each figure to `out_dir` and close it."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, figure in figures.items():
        figure.savefig(out_dir / name, dpi=150, metadata=PNG_METADATA)
        plt.close(figure)
