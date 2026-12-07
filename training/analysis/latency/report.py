"""The latency-fit findings text and test-set figure.

Neither depends on the generation time, so re-running on the same data gives the same
files.
"""

from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # non-interactive backend: this module only ever saves files

import matplotlib.pyplot as plt  # noqa: E402 (must follow matplotlib.use)
from matplotlib.figure import Figure  # noqa: E402

REPORT_FILE = "latency-model.md"
FIGURE_FILE = "latency-model-test.png"
MODEL_COLOUR, BASELINE_COLOUR = "#1b9e77", "#d95f02"


@dataclass(frozen=True)
class ErrorStats:
    median_abs_ms: float
    p90_abs_ms: float
    mean_signed_ms: float  # predicted minus measured


@dataclass(frozen=True)
class FitResult:
    intercept_ms: float
    ping_coef: float
    upload_kb_coef: float
    idle_s_coef: float
    fit_scans: int
    test_scans: int
    fitted_at: str
    first_scan_at: str
    last_scan_at: str
    model_error: ErrorStats
    baseline_error: ErrorStats
    measured: list[float]
    model_predicted: list[float]
    baseline_predicted: list[float]


def _row(label: str, stats: ErrorStats) -> str:
    return (
        f"| {label} | {stats.median_abs_ms:.1f} | {stats.p90_abs_ms:.1f} "
        f"| {stats.mean_signed_ms:+.1f} |"
    )


def build_report(result: FitResult) -> str:
    """Coefficients, counts, the test error table and the calibration time range."""
    lines = [
        "# Round-trip latency model",
        "",
        "Least squares on the calibration scans: measured server round trip against the",
        "ping, the upload size and the idle gap before the request.",
        "",
        "## Calibration scans",
        "",
        f"- Time range: {result.first_scan_at} to {result.last_scan_at}",
        f"- Fit scans (earliest 80%): {result.fit_scans}",
        f"- Test scans (latest 20%): {result.test_scans}",
        "",
        "## Coefficients",
        "",
        "| Term | Value |",
        "| --- | --- |",
        f"| Intercept (ms) | {result.intercept_ms:.3f} |",
        f"| Ping (ms per ms) | {result.ping_coef:.3f} |",
        f"| Upload (ms per KB) | {result.upload_kb_coef:.3f} |",
        f"| Idle (ms per s) | {result.idle_s_coef:.3f} |",
        "",
        "## Test error",
        "",
        "Predicted minus measured, on the test scans. The baseline is the ping plus a",
        "fixed allowance. Model predictions are floored at the ping, as the app does.",
        "",
        "| Estimate | Median abs (ms) | p90 abs (ms) | Mean signed (ms) |",
        "| --- | --- | --- | --- |",
        _row("Model", result.model_error),
        _row("Baseline", result.baseline_error),
        "",
        f"![Predicted vs measured]({FIGURE_FILE})",
        "",
    ]
    return "\n".join(lines)


def render_figure(result: FitResult) -> Figure:
    """Predicted against measured on the test scans, with the y = x line."""
    figure, ax = plt.subplots(figsize=(6, 6))
    ax.scatter(
        result.measured, result.baseline_predicted, s=14, color=BASELINE_COLOUR, label="Baseline"
    )
    ax.scatter(result.measured, result.model_predicted, s=14, color=MODEL_COLOUR, label="Model")
    low = min([*result.measured, *result.model_predicted, *result.baseline_predicted])
    high = max([*result.measured, *result.model_predicted, *result.baseline_predicted])
    ax.plot([low, high], [low, high], color="gray", linestyle="--", label="y = x")
    ax.set_xlabel("Measured round trip (ms)")
    ax.set_ylabel("Predicted round trip (ms)")
    ax.set_title("Round-trip model on held-out scans")
    ax.legend()
    figure.tight_layout()
    return figure


def save_figure(figure: Figure, path: Path) -> None:
    """Write the figure as a PNG (no matplotlib version inside) and close it."""
    figure.savefig(path, dpi=150, metadata={"Software": None})
    plt.close(figure)
