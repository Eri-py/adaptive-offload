"""Tests for `analysis.live.figures`: every PNG is written, with or without data."""

from pathlib import Path
from typing import Any

import pandas as pd

from analysis.live.figures import FIGURE_FILES, render_figures, save_figures
from analysis.live.metrics import compute_metrics

RESAMPLES = 100


def _scan(condition: str, path: str, reason: str, **fields: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "condition": condition,
        "path": path,
        "reason": reason,
        "photo_source": "sample",
        "payload_bytes": 1000,
        "budget_ms": 300.0,
        "budget_met": True,
        "phone_ms": 30.0,
        "phone_prepare_ms": 8.0,
        "phone_decode_ms": 10.0,
        "phone_model_ms": 15.0,
        "phone_postprocess_ms": 5.0,
        "total_wait_ms": 100.0,
        "predicted_round_trip_ms": None,
        "server_round_trip_ms": None,
        "server_compute_ms": None,
        "phone_found": None,
        "server_found": None,
        "known_objects": None,
    }
    row.update(fields)
    return row


def _full_frame() -> pd.DataFrame:
    return pd.DataFrame(
        [
            _scan(
                "wifi",
                "phone",
                "confident",
                phone_found=3,
                server_found=4,
                known_objects=5,
                server_round_trip_ms=100.0,
                predicted_round_trip_ms=90.0,
            ),
            _scan(
                "wifi",
                "server",
                "fits",
                total_wait_ms=300.0,
                phone_found=2,
                server_found=4,
                known_objects=5,
                server_round_trip_ms=200.0,
                predicted_round_trip_ms=150.0,
            ),
            _scan("wifi", "phone_kept", "over_budget", budget_met=False, total_wait_ms=400.0),
            _scan("lte", "server", "no_budget", budget_ms=None, total_wait_ms=600.0),
            _scan("lte", "phone_kept", "server_failed", budget_ms=None),
        ]
    )


def _render_and_save(df: pd.DataFrame, out_dir: Path) -> None:
    metrics = compute_metrics(df, resamples=RESAMPLES)
    save_figures(render_figures(df, metrics), out_dir)


def test_every_png_is_written(tmp_path: Path) -> None:
    _render_and_save(_full_frame(), tmp_path)

    for name in FIGURE_FILES:
        assert (tmp_path / name).stat().st_size > 0


def test_pngs_are_written_when_a_group_has_no_data(tmp_path: Path) -> None:
    # lte has no sample scans with ground truth and no predictions; wifi has no camera scans.
    df = _full_frame()
    df = df[~((df["condition"] == "lte") & (df["path"] == "phone_kept"))]

    _render_and_save(df, tmp_path)

    for name in FIGURE_FILES:
        assert (tmp_path / name).exists()


def test_pngs_are_written_with_no_scans_at_all(tmp_path: Path) -> None:
    empty = _full_frame().iloc[0:0]

    _render_and_save(empty, tmp_path)

    for name in FIGURE_FILES:
        assert (tmp_path / name).exists()


def test_empty_panel_says_no_data() -> None:
    empty = _full_frame().iloc[0:0]
    figures = render_figures(empty, compute_metrics(empty, resamples=RESAMPLES))

    for figure in figures.values():
        texts = [t.get_text() for ax in figure.axes for t in ax.texts]
        assert "no data" in texts


def test_save_creates_missing_out_dir(tmp_path: Path) -> None:
    out_dir = tmp_path / "nested" / "findings"

    _render_and_save(_full_frame(), out_dir)

    assert (out_dir / FIGURE_FILES[0]).exists()
