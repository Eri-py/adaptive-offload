"""One-shot test report for the frozen cascade threshold.

`main()` reads the threshold from `detection.json` (written by `tune.py` from validation alone)
and scores it on the test records. There is deliberately no way to pass a threshold in.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
import pandas as pd
from common.db import get_engine
from dotenv import load_dotenv

from coco.cascade import config, detection_config
from coco.cascade.store import read_records
from shared import tracking
from shared.routing import bootstrap_mean_difference

TEST_SPLIT = "test"
EXPERIMENT_NAME = "detection-cascade"
BOOTSTRAP_SEED = 42

_PHONE_SCORE = f"{config.PHONE_MODEL_NAME}_image_score"
_PHONE_ACCURACY = f"{config.PHONE_MODEL_NAME}_accuracy"
_SERVER_ACCURACY = f"{config.SERVER_MODEL_NAME}_accuracy"


@dataclass(frozen=True)
class Interval:
    mean: float
    ci_low: float
    ci_high: float


@dataclass(frozen=True)
class Report:
    """Test-split numbers for one frozen threshold."""

    threshold: float
    n_images: int
    local: Interval
    server: Interval
    cascade: Interval
    given_up: Interval  # always-server minus cascade accuracy; positive means accuracy lost
    escalated: int
    escalation_share: float
    calls_avoided: int
    calls_avoided_share: float


def evaluate(test: pd.DataFrame, threshold: float) -> Report:
    """Score the cascade at `threshold`: answer locally when the phone score >= threshold."""
    if threshold <= 0:
        raise ValueError(f"cascade threshold must be > 0, got {threshold}")
    n = len(test)
    if n == 0:
        raise ValueError("no test records to evaluate")
    image_ids = test["image_id"].to_numpy()
    phone = test[_PHONE_ACCURACY].to_numpy(dtype=float)
    server = test[_SERVER_ACCURACY].to_numpy(dtype=float)
    escalate = test[_PHONE_SCORE].to_numpy(dtype=float) < threshold
    cascade = np.where(escalate, server, phone)

    escalated = int(escalate.sum())
    return Report(
        threshold=threshold,
        n_images=n,
        local=_interval(image_ids, phone),
        server=_interval(image_ids, server),
        cascade=_interval(image_ids, cascade),
        given_up=_interval(image_ids, server - cascade),
        escalated=escalated,
        escalation_share=escalated / n,
        calls_avoided=n - escalated,
        calls_avoided_share=(n - escalated) / n,
    )


def _interval(image_ids: npt.NDArray[np.generic], values: npt.NDArray[np.float64]) -> Interval:
    ci = bootstrap_mean_difference(image_ids, values, seed=BOOTSTRAP_SEED)
    return Interval(mean=float(values.mean()), ci_low=ci.ci_low, ci_high=ci.ci_high)


def format_report(report: Report, block: detection_config.CascadeBlock) -> str:
    """Markdown tables; no timestamps, so two runs of the same inputs diff clean."""

    def row(name: str, interval: Interval, calls: str) -> str:
        return (
            f"| {name} | {interval.mean:.4f} | [{interval.ci_low:.4f}, {interval.ci_high:.4f}] "
            f"| {calls} |"
        )

    n = report.n_images
    return "\n".join(
        [
            "# Detection cascade: test report",
            "",
            f"- threshold: {report.threshold!r} (chosen on validation, frozen before this run)",
            f"- chosen_on: {block.chosen_on.isoformat()}",
            f"- split seed: {block.split_seed}, bootstrap seed: {BOOTSTRAP_SEED}",
            f"- test images: {n}",
            "",
            "| policy | accuracy | 95% CI | server calls |",
            "|---|---|---|---|",
            row("always-local", report.local, "0 (0.0%)"),
            row("always-server", report.server, f"{n} (100.0%)"),
            row(
                "cascade",
                report.cascade,
                f"{report.escalated} ({report.escalation_share:.1%})",
            ),
            "",
            f"Server calls avoided: {report.calls_avoided} of {n} "
            f"({report.calls_avoided_share:.1%}).",
            "",
            f"Accuracy given up vs. always-server: {report.given_up.mean:.4f} "
            f"(95% CI [{report.given_up.ci_low:.4f}, {report.given_up.ci_high:.4f}]).",
        ]
    )


def tracked_metrics(report: Report) -> dict[str, float]:
    return {
        "test_accuracy_local": report.local.mean,
        "test_accuracy_server": report.server.mean,
        "test_accuracy_cascade": report.cascade.mean,
        "test_accuracy_given_up": report.given_up.mean,
        "test_accuracy_given_up_ci_low": report.given_up.ci_low,
        "test_accuracy_given_up_ci_high": report.given_up.ci_high,
        "test_escalation_share": report.escalation_share,
        "test_server_calls_avoided": float(report.calls_avoided),
        "test_server_calls_avoided_share": report.calls_avoided_share,
    }


def cascade_test(report: Report) -> detection_config.CascadeTest:
    return detection_config.CascadeTest(
        accuracy_given_up=report.given_up.mean,
        ci_low=report.given_up.ci_low,
        ci_high=report.given_up.ci_high,
        calls_avoided_share=report.calls_avoided_share,
        n_images=report.n_images,
    )


def main() -> None:
    settings = detection_config.read(config.DETECTION_CONFIG_PATH)
    block = settings.cascade
    if block is None:
        raise RuntimeError(
            "detection.json has no cascade threshold: run python -m coco.cascade.tune first"
        )
    load_dotenv(config.COCO_DIR.parents[1] / ".env")
    test = read_records(get_engine(), TEST_SPLIT)
    report = evaluate(test, block.threshold)
    print(format_report(report, block))
    detection_config.write_cascade_test(config.DETECTION_CONFIG_PATH, cascade_test(report))

    params = {
        "threshold": block.threshold,
        "seed": block.split_seed,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "chosen_on": block.chosen_on.isoformat(),
        "tolerance": block.tolerance,
        "n_test_images": report.n_images,
        "n_escalated": report.escalated,
        "input_size": settings.input_size,
        "conf_threshold": settings.conf_threshold,
        "iou_threshold": settings.iou_threshold,
        "max_detections": settings.max_detections,
        "pad_value": settings.pad_value,
    }
    with tracking.run("cascade-test", params, experiment=EXPERIMENT_NAME) as handle:
        tracking.log_metrics(handle, tracked_metrics(report))


if __name__ == "__main__":
    main()
