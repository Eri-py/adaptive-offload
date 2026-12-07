"""Tests for the latency findings text and figure."""

from pathlib import Path

from analysis.latency.report import ErrorStats, FitResult, build_report, render_figure, save_figure


def _result() -> FitResult:
    return FitResult(
        intercept_ms=12.5,
        ping_coef=1.25,
        upload_kb_coef=0.5,
        idle_s_coef=3.0,
        fit_scans=24,
        test_scans=6,
        fitted_at="2026-12-01T10:23:00+00:00",
        first_scan_at="2026-12-01T10:00:00+00:00",
        last_scan_at="2026-12-01T10:29:00+00:00",
        model_error=ErrorStats(5.0, 9.0, -0.5),
        baseline_error=ErrorStats(40.0, 80.0, 25.0),
        measured=[100.0, 200.0],
        model_predicted=[105.0, 195.0],
        baseline_predicted=[150.0, 240.0],
    )


def test_report_has_coefficients_counts_errors_and_range() -> None:
    text = build_report(_result())
    assert "| Intercept (ms) | 12.500 |" in text
    assert "Fit scans (earliest 80%): 24" in text
    assert "Test scans (latest 20%): 6" in text
    assert "| Model | 5.0 | 9.0 | -0.5 |" in text
    assert "| Baseline | 40.0 | 80.0 | +25.0 |" in text
    assert "2026-12-01T10:00:00+00:00 to 2026-12-01T10:29:00+00:00" in text
    assert build_report(_result()) == text


def test_figure_is_saved_as_a_png(tmp_path: Path) -> None:
    path = tmp_path / "figure.png"
    save_figure(render_figure(_result()), path)
    assert path.read_bytes().startswith(b"\x89PNG")
