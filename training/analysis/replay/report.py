"""The cascade-replay findings text and figure.

Neither depends on the generation time, so re-running on the same data gives the same
files.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # non-interactive backend: this module only ever saves files

import matplotlib.pyplot as plt  # noqa: E402 (must follow matplotlib.use)
from matplotlib.figure import Figure  # noqa: E402

from analysis.live.metrics import Interval  # noqa: E402
from analysis.replay.replay import BudgetResult, ReplayResults  # noqa: E402

REPORT_FILE = "cascade-replay.md"
FIGURE_FILE = "cascade-replay.png"
COMMAND = "python -m analysis.replay.run"
FOUND_COLOUR, MET_COLOUR = "#1b9e77", "#7570b3"
PHONE_COLOUR, SERVER_COLOUR = "#d95f02", "#666666"
ON_TIME_COLOUR, BETTER_COLOUR = "#e7298a", "#444444"
NO_BUDGET = "No budget"
NOT_APPLICABLE = "—"

_TABLE_HEADER = (
    "| Budget | Offload share | Budget met | Objects found | On-time found "
    "| Median wait (ms) | p90 wait (ms) | Server calls saved |",
    "| --- | --- | --- | --- | --- | --- | --- | --- |",
)


def _pct(value: float | None, interval: Interval | None = None) -> str:
    if value is None:
        return NOT_APPLICABLE
    text = f"{value * 100:.0f}%"
    if interval is not None:
        text += f" ({interval.low * 100:.0f}-{interval.high * 100:.0f}%)"
    return text


def _label(budget_ms: int | None) -> str:
    return NO_BUDGET if budget_ms is None else f"{budget_ms} ms"


def _budget_row(result: BudgetResult) -> str:
    return (
        f"| {_label(result.budget_ms)} "
        f"| {_pct(result.offload, result.offload_ci)} "
        f"| {_pct(result.met, result.met_ci)} "
        f"| {_pct(result.found, result.found_ci)} "
        f"| {_pct(result.on_time_found, result.on_time_found_ci)} "
        f"| {result.median_wait_ms:.0f} | {result.p90_wait_ms:.0f} "
        f"| {result.calls_saved} ({_pct(result.saved_share)}) |"
    )


def _budget_table(rows: tuple[BudgetResult, ...]) -> list[str]:
    return [*_TABLE_HEADER, *(_budget_row(row) for row in rows), ""]


def _baseline_lines(results: ReplayResults) -> list[str]:
    phone, server = results.always_phone, results.always_server.baseline
    lines = [
        "| Policy | Objects found | Median wait (ms) | p90 wait (ms) |",
        "| --- | --- | --- | --- |",
    ]
    for name, base in (("Always phone", phone), ("Always server", server)):
        lines.append(
            f"| {name} | {_pct(base.found, base.found_ci)} "
            f"| {base.median_wait_ms:.0f} | {base.p90_wait_ms:.0f} |"
        )
    lines += [
        "",
        "The always-server wait is its round trip alone, with no phone run in it.",
        "",
        "Per budget, always offloading and always running the phone:",
        "",
        "| Budget | Server budget met | Server on-time found | Phone on-time found |",
        "| --- | --- | --- | --- |",
    ]
    for met, server_on_time, phone_on_time in zip(
        results.always_server.met, server.on_time, phone.on_time, strict=True
    ):
        lines.append(
            f"| {_label(met.budget_ms)} | {_pct(met.share, met.ci)} "
            f"| {_pct(server_on_time.share, server_on_time.ci)} "
            f"| {_pct(phone_on_time.share, phone_on_time.ci)} |"
        )
    return [*lines, ""]


def _comparison_lines(results: ReplayResults) -> list[str]:
    comparison = results.comparison
    if comparison.skipped_reason is not None:
        return [f"Skipped: {comparison.skipped_reason}.", ""]
    return [
        f"The latest {comparison.held_out_scans} scans, which the model was not fitted on.",
        "",
        "### Recorded estimate (ping + allowance)",
        "",
        *_budget_table(comparison.recorded),
        "### Fitted model",
        "",
        *_budget_table(comparison.model),
    ]


def build_report(results: ReplayResults, first_scan_at: str, last_scan_at: str) -> str:
    """The findings markdown for `results`; the times are the first and last usable scans."""
    lines = [
        "# Cascade replay",
        "",
        "The app's routing rule replayed over the calibration scans. Each scan holds a real",
        "phone run, a real server round trip and the ground truth, so every budget is",
        "replayed on the same scans.",
        "",
        "On-time found is the share of all ground-truth objects found by answers that",
        "arrive within the budget; an answer that misses the budget finds nothing.",
        "",
        "## Scans",
        "",
        f"- Used: {results.used}",
        f"- Left out: {results.left_out}",
        f"- Time range: {first_scan_at} to {last_scan_at}",
        "",
        "## Replay by budget",
        "",
        *_budget_table(results.budgets),
        f"![Replay by budget]({FIGURE_FILE})",
        "",
        "## Baselines",
        "",
        *_baseline_lines(results),
        "## Estimator comparison on held-out scans",
        "",
        *_comparison_lines(results),
        "## Caveats",
        "",
        "- The recorded estimate came from a run where every unsure scan was offloaded.",
        "  Under a budget, fewer real round trips would have fed the estimate.",
        "- All scans come from one network.",
        "- The fitted model was fitted on the other 80% of these scans.",
        "",
        "## Regenerate",
        "",
        f"    {COMMAND}",
        "",
    ]
    return "\n".join(lines)


def render_figure(results: ReplayResults) -> Figure:
    """Objects found, budget met and on-time found against budget, with the baselines."""
    budgeted = [row for row in results.budgets if row.budget_ms is not None]
    budgets = [row.budget_ms for row in budgeted if row.budget_ms is not None]
    better = [
        100 * max(phone.share, server.share)
        for phone, server in zip(
            results.always_phone.on_time, results.always_server.baseline.on_time, strict=True
        )
    ]
    figure, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(
        budgets,
        [100 * row.found for row in budgeted],
        marker="o",
        color=FOUND_COLOUR,
        label="Objects found",
    )
    ax.plot(
        budgets,
        [100 * (row.met or 0.0) for row in budgeted],
        marker="o",
        color=MET_COLOUR,
        label="Budget met",
    )
    ax.plot(
        budgets,
        [100 * (row.on_time_found or 0.0) for row in budgeted],
        marker="o",
        color=ON_TIME_COLOUR,
        label="On-time found",
    )
    ax.plot(
        budgets,
        better,
        linestyle="--",
        color=BETTER_COLOUR,
        label="Better baseline: on-time found",
    )
    ax.axhline(
        100 * results.always_phone.found,
        color=PHONE_COLOUR,
        linestyle="--",
        label="Always phone: objects found",
    )
    ax.axhline(
        100 * results.always_server.baseline.found,
        color=SERVER_COLOUR,
        linestyle=":",
        label="Always server: objects found",
    )
    ax.plot(
        budgets,
        [100 * row.share for row in results.always_server.met],
        linestyle=":",
        color=MET_COLOUR,
        label="Always server: budget met",
    )
    ax.set_xlabel("Latency budget (ms)")
    ax.set_ylabel("Share of scans or objects (%)")
    ax.set_title("Cascade replay by budget")
    ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1), fontsize="small")
    figure.tight_layout()
    return figure


def save_figure(figure: Figure, path: Path) -> None:
    """Write the figure as a PNG (no matplotlib version inside) and close it."""
    figure.savefig(path, dpi=150, metadata={"Software": None})
    plt.close(figure)
