"""Build the text of `findings/live-evaluation.md` from the computed metrics.

The text depends only on its inputs (no generation time), so re-running on the same
data gives the same file.
"""

from analysis.live.figures import (
    ACCURACY_FILE,
    LATENCY_FILE,
    NO_DATA,
    PATH_SPLIT_FILE,
    PHONE_STAGES_FILE,
    ROUND_TRIP_FILE,
)
from analysis.live.metrics import (
    ALL_PATHS,
    KEPT_REASONS,
    OVERALL,
    PATHS,
    STAGE_COLUMNS,
    CalibrationAccuracy,
    ComputeSaved,
    Interval,
    LiveMetrics,
)
from analysis.live.windows import Window

WINDOWS_FILE = "findings/live-evaluation-windows.csv"


def _ms(value: float | None) -> str:
    return NO_DATA if value is None else f"{value:.1f} ms"


def _pct(value: float | None) -> str:
    return NO_DATA if value is None else f"{value:.1%}"


def _interval(interval: Interval | None, unit: str) -> str:
    if interval is None:
        return NO_DATA
    if unit == "%":
        return f"[{interval.low:.1%}, {interval.high:.1%}]"
    return f"[{interval.low:.1f}, {interval.high:.1f}] ms"


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return lines


def _windows_section(windows: list[Window], analysed: int, excluded: int) -> list[str]:
    rows = [[w.label, w.start.isoformat(), w.end.isoformat()] for w in windows]
    return [
        "## Windows",
        "",
        *(_table(["label", "start", "end"], rows) if rows else [f"{NO_DATA} (no windows listed)"]),
        "",
        f"Analysed scans: {analysed}. Excluded scans (recorded outside every window): {excluded}.",
        "",
    ]


def _path_split_section(metrics: LiveMetrics) -> list[str]:
    rows = []
    for group in [*metrics.conditions, OVERALL]:
        split = metrics.path_split[group]
        if split is None:
            rows.append([group, "0", *[NO_DATA] * 4])
            continue
        kept = ", ".join(f"{r} {split.kept_by_reason[r]}" for r in KEPT_REASONS)
        rows.append(
            [
                group,
                str(split.n),
                *(f"{split.counts[p]} ({_pct(split.shares[p])})" for p in PATHS),
                kept,
            ]
        )
    return [
        "## Path split",
        "",
        *_table(["condition", "n", "phone", "server", "phone_kept", "kept by reason"], rows),
        "",
        f"![Path split]({PATH_SPLIT_FILE})",
        "",
    ]


def _latency_section(metrics: LiveMetrics) -> list[str]:
    rows = []
    for group in [*metrics.conditions, OVERALL]:
        for path in (ALL_PATHS, *PATHS):
            stats = metrics.latency[group][path]
            if stats is None:
                rows.append([group, path, "0", NO_DATA, NO_DATA, NO_DATA])
                continue
            if stats.budget_met_share is None:
                met = f"{NO_DATA} (n={stats.budget_n})"
            else:
                met = (
                    f"{_pct(stats.budget_met_share)} (n={stats.budget_n}) "
                    f"{_interval(stats.budget_met_ci, '%')}"
                )
            rows.append(
                [
                    group,
                    path,
                    str(stats.n),
                    _ms(stats.median_wait_ms),
                    _ms(stats.p90_wait_ms),
                    met,
                ]
            )
    return [
        "## Total wait and budget",
        "",
        *_table(["condition", "path", "n", "median wait", "p90 wait", "budget met"], rows),
        "",
        f"![Total wait per scan]({LATENCY_FILE})",
        "",
    ]


def _stages_section(metrics: LiveMetrics) -> list[str]:
    rows = []
    for group in [*metrics.conditions, OVERALL]:
        stats = metrics.latency[group][ALL_PATHS]
        if stats is None:
            rows.append([group, "0", *[NO_DATA] * (len(STAGE_COLUMNS) + 1)])
            continue
        rows.append(
            [
                group,
                str(stats.n),
                *(_ms(stats.stage_median_ms[stage]) for stage in STAGE_COLUMNS),
                str(stats.decomposition_failures),
            ]
        )
    return [
        "## Phone time by stage",
        "",
        *_table(
            ["condition", "n", *STAGE_COLUMNS, "decomposition failures"],
            rows,
        ),
        "",
        f"![Median phone time by stage]({PHONE_STAGES_FILE})",
        "",
    ]


def _accuracy_section(metrics: LiveMetrics) -> list[str]:
    rows = []
    for group in [*metrics.conditions, OVERALL]:
        cost = metrics.accuracy_cost[group]
        if cost is None:
            rows.append([group, "0", *[NO_DATA] * 5, "0"])
            continue
        rows.append(
            [
                group,
                str(cost.n),
                f"{cost.phone_found} of {cost.known_objects}",
                f"{cost.server_found} of {cost.known_objects}",
                f"{cost.final_found} of {cost.known_objects}",
                _pct(cost.accuracy_given_up),
                _interval(cost.accuracy_given_up_ci, "%"),
                str(cost.without_other_path),
            ]
        )
    return [
        "## Accuracy cost",
        "",
        "Sample scans with ground truth for both runs. Accuracy given up is "
        "(server found - final found) / known objects. Samples must be scanned with "
        '"also run the other path" on; "samples without the other path" counts sample '
        "scans answered on the phone with no server run, and a non-zero count means "
        "accuracy given up is biased low.",
        "",
        *_table(
            [
                "condition",
                "n",
                "phone found",
                "server found",
                "final found",
                "accuracy given up",
                "interval",
                "samples without the other path",
            ],
            rows,
        ),
        "",
        f"![Accuracy cost]({ACCURACY_FILE})",
        "",
    ]


def _median_compute(saved: ComputeSaved) -> str:
    if saved.median_server_compute_ms is None:
        return NO_DATA
    return f"{saved.median_server_compute_ms:.1f} ms (n={saved.compute_n})"


def _compute_section(metrics: LiveMetrics) -> list[str]:
    rows = []
    for group in [*metrics.conditions, OVERALL]:
        saved = metrics.compute_saved[group]
        if saved is None:
            rows.append([group, "0", *[NO_DATA] * 5])
            continue
        rows.append(
            [
                group,
                str(saved.n),
                f"{saved.avoided_calls} ({_pct(saved.avoided_share)})",
                _interval(saved.avoided_share_ci, "%"),
                _median_compute(saved),
                _ms(saved.gpu_saved_ms),
                f"{saved.uploads_saved_bytes} bytes",
            ]
        )
    return [
        "## Server work saved",
        "",
        "Avoided = every scan whose answer came from the phone without a server call by "
        "the cascade (path phone, or phone_kept for over_budget and no_estimate; "
        "server_failed did call the server). Counterfactual other-path runs do not count "
        "as cascade calls. Median server compute is the session median over all "
        "analysed scans, used for every row.",
        "",
        *_table(
            [
                "condition",
                "n",
                "server calls avoided",
                "interval",
                "median server compute",
                "server time saved",
                "upload saved",
            ],
            rows,
        ),
        "",
    ]


def _prediction_section(metrics: LiveMetrics) -> list[str]:
    rows = []
    for group in [*metrics.conditions, OVERALL]:
        error = metrics.prediction_error[group]
        if error.n == 0:
            rows.append([group, "0", *[NO_DATA] * 4, str(error.reached_server_without_prediction)])
            continue
        rows.append(
            [
                group,
                str(error.n),
                _ms(error.median_ms),
                _interval(error.median_ci, "ms"),
                _ms(error.mean_abs_ms),
                _ms(error.p90_abs_ms),
                str(error.reached_server_without_prediction),
            ]
        )
    return [
        "## Round-trip prediction error",
        "",
        "Error is measured minus predicted round trip, over scans with both.",
        "",
        *_table(
            [
                "condition",
                "n",
                "median error",
                "interval",
                "mean absolute error",
                "p90 absolute error",
                "reached server without prediction",
            ],
            rows,
        ),
        "",
        f"![Predicted vs. measured round trip]({ROUND_TRIP_FILE})",
        "",
    ]


def _calibration_section(calibration: CalibrationAccuracy | None) -> list[str]:
    intro = [
        "## Calibration accuracy",
        "",
        "Calibration scans are left out of every other result. Objects found out of known "
        "objects, over calibration scans with a server run and at least one known object.",
        "",
    ]
    if calibration is None:
        return [*intro, f"{NO_DATA}: no usable calibration scans.", ""]
    rows = [
        [
            model,
            f"{found} of {calibration.known_objects}",
            _pct(share),
            _interval(interval, "%"),
        ]
        for model, found, share, interval in (
            ("phone", calibration.phone_found, calibration.phone_share, calibration.phone_share_ci),
            (
                "server",
                calibration.server_found,
                calibration.server_share,
                calibration.server_share_ci,
            ),
        )
    ]
    return [
        *intro,
        f"Calibration scans used: {calibration.n}.",
        "",
        *_table(["model", "found", "share of known", "interval"], rows),
        "",
    ]


def _regenerate_section() -> list[str]:
    return [
        "## Regenerate",
        "",
        f"Fill in `{WINDOWS_FILE}` (label, start, end, with UTC offsets), then from `training/`:",
        "",
        "```",
        "python -m analysis.live.evaluate",
        "```",
        "",
        "Options: `--windows PATH` and `--out-dir PATH`.",
        "",
    ]


def build_report(
    windows: list[Window],
    metrics: LiveMetrics,
    analysed: int,
    excluded: int,
    calibration: CalibrationAccuracy | None = None,
) -> str:
    """The findings markdown for the labelled scans and their metrics.

    `calibration` is the separate calibration-scan accuracy; None renders "no data".
    """
    lines = ["# Live evaluation", ""]
    lines += _windows_section(windows, analysed, excluded)
    if analysed == 0:
        lines += [f"{NO_DATA}: no scans fall inside any window.", ""]
    else:
        lines += _path_split_section(metrics)
        lines += _latency_section(metrics)
        lines += _stages_section(metrics)
        lines += _accuracy_section(metrics)
        lines += _compute_section(metrics)
        lines += _prediction_section(metrics)
    lines += _calibration_section(calibration)
    lines += _regenerate_section()
    return "\n".join(lines)
