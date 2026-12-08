"""The server cost curve findings text and figure.

Neither depends on the generation time, so re-running on the same data gives the same
files.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # non-interactive backend: this module only ever saves files

import matplotlib.pyplot as plt  # noqa: E402 (must follow matplotlib.use)
from matplotlib.figure import Figure  # noqa: E402

from analysis.cost.curve import SHIPPED_TOLERANCE, CostCurve, CurveRow  # noqa: E402
from analysis.live.metrics import Interval  # noqa: E402

REPORT_FILE = "server-cost-curve.md"
FIGURE_FILE = "server-cost-curve.png"
COMMAND = "python -m analysis.cost.run"
CASCADE_COLOUR, RANDOM_COLOUR = "#1b9e77", "#d95f02"
SHIPPED_LABEL = "shipped"

_TABLE_HEADER = (
    "| Tolerance | Threshold | Test calls avoided | Accuracy lost (95% CI) "
    "| Random-keep accuracy lost | Server GFLOPs avoided per 1,000 scans "
    "| Phone escalated | Phone objects found (95% CI) |",
    "| --- | --- | --- | --- | --- | --- | --- | --- |",
)


def _pct(value: float, interval: Interval | None = None) -> str:
    text = f"{value * 100:.1f}%"
    if interval is not None:
        text += f" ({interval.low * 100:.1f}-{interval.high * 100:.1f}%)"
    return text


def _row(row: CurveRow) -> str:
    lost = row.given_up
    return (
        f"| {row.tolerance:.2f} | {row.threshold:.4f} "
        f"| {_pct(row.calls_avoided_share)} "
        f"| {lost.mean * 100:.2f}% ({lost.ci_low * 100:.2f}-{lost.ci_high * 100:.2f}%) "
        f"| {row.random_given_up * 100:.2f}% "
        f"| {row.gflops_avoided:,.0f} "
        f"| {_pct(row.phone_escalated)} "
        f"| {_pct(row.phone_found, row.phone_found_ci)} |"
    )


def _shipped_line(curve: CostCurve) -> str:
    """Setup line comparing the app's configured threshold with the shipped tolerance's row."""
    shipped = curve.shipped_threshold
    row = next(row for row in curve.rows if row.tolerance == SHIPPED_TOLERANCE)
    if shipped == row.threshold:
        return (
            f"- The app's shipped threshold ({shipped!r}) is the {SHIPPED_TOLERANCE:.2f} row "
            "and is unchanged."
        )
    return (
        f"- MISMATCH: the app's shipped threshold ({shipped!r}) is not the "
        f"{SHIPPED_TOLERANCE:.2f} row's ({row.threshold!r})."
    )


def build_report(curve: CostCurve) -> str:
    """The findings markdown for `curve`."""
    lines = [
        "# Server cost curve",
        "",
        "How much server work the cascade can avoid, and what each step costs in accuracy.",
        "",
        "## Setup",
        "",
        "- Each threshold is chosen on validation records only, with the shipped rule: the",
        "  fewest escalations whose accuracy stays within the tolerance of always-server.",
        "- Calls avoided and accuracy lost are measured on the test records",
        f"  ({curve.test_images} images). Accuracy lost is always-server minus cascade.",
        "- Random-keep accuracy lost is the accuracy lost by keeping the same share of images",
        "  on the phone at random: calls avoided times (server accuracy minus phone accuracy).",
        "- Phone escalated and objects found come from the real-phone calibration scans",
        f"  ({curve.calibration_scans} used, {curve.calibration_left_out} left out).",
        _shipped_line(curve),
        "",
        "## Curve",
        "",
        *_TABLE_HEADER,
        *(_row(row) for row in curve.rows),
        "",
        f"![Server cost curve]({FIGURE_FILE})",
        "",
        "## Baselines",
        "",
        f"- Always phone, test accuracy: {curve.local_accuracy * 100:.2f}%",
        f"- Always server, test accuracy: {curve.server_accuracy * 100:.2f}%",
        "- Always server, calibration objects found: "
        f"{_pct(curve.always_server_found, curve.always_server_found_ci)}",
        f"- Phone model: {curve.phone_gflops:g} GFLOPs per image",
        f"- Server model: {curve.server_gflops:g} GFLOPs per image",
        "",
        "## Regenerate",
        "",
        f"    {COMMAND}",
        "",
    ]
    return "\n".join(lines)


def render_figure(curve: CostCurve) -> Figure:
    """Accuracy lost against calls avoided for the cascade and the random baseline."""
    avoided = [100 * row.calls_avoided_share for row in curve.rows]
    lost = [100 * row.given_up.mean for row in curve.rows]
    errors = [
        [100 * (row.given_up.mean - row.given_up.ci_low) for row in curve.rows],
        [100 * (row.given_up.ci_high - row.given_up.mean) for row in curve.rows],
    ]
    figure, ax = plt.subplots(figsize=(8, 5))
    ax.errorbar(
        avoided,
        lost,
        yerr=errors,
        marker="o",
        capsize=3,
        color=CASCADE_COLOUR,
        label="Cascade (95% CI)",
    )
    ax.plot(
        avoided,
        [100 * row.random_given_up for row in curve.rows],
        linestyle="--",
        color=RANDOM_COLOUR,
        label="Random keep",
    )
    shipped = next(row for row in curve.rows if row.tolerance == SHIPPED_TOLERANCE)
    ax.annotate(
        SHIPPED_LABEL,
        (100 * shipped.calls_avoided_share, 100 * shipped.given_up.mean),
        textcoords="offset points",
        xytext=(8, -14),
    )
    ax.set_xlabel("Server calls avoided on test (%)")
    ax.set_ylabel("Accuracy lost against always-server (%)")
    ax.set_title("Server cost curve")
    ax.legend(loc="upper left")
    figure.tight_layout()
    return figure


def save_figure(figure: Figure, path: Path) -> None:
    """Write the figure as a PNG (no matplotlib version inside) and close it."""
    figure.savefig(path, dpi=150, metadata={"Software": None})
    plt.close(figure)
