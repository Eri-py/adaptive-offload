"""Chooses the cascade threshold from validation records alone and freezes it in `detection.json`.

The rule is "answer locally when the phone's `image_score` >= threshold, otherwise escalate to the
server". The threshold is the one that escalates the fewest images while the cascade's mean
accuracy stays within a tolerance of always-server. Test rows are never read here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import numpy.typing as npt
import pandas as pd
from common.db import get_engine
from dotenv import load_dotenv
from sklearn.metrics import roc_auc_score
from sqlalchemy import Engine

from coco.cascade import config, detection_config
from coco.cascade.store import read_records
from shared import tracking

VALIDATION_SPLIT = "validation"
EXPERIMENT_NAME = "detection-cascade"

_PHONE_SCORE = f"{config.PHONE_MODEL_NAME}_image_score"
_PHONE_ACCURACY = f"{config.PHONE_MODEL_NAME}_accuracy"
_SERVER_ACCURACY = f"{config.SERVER_MODEL_NAME}_accuracy"


@dataclass(frozen=True)
class Choice:
    """The frozen threshold and the validation numbers it was chosen on."""

    threshold: float
    escalation_share: float
    cascade_accuracy: float
    local_accuracy: float
    server_accuracy: float
    validation_auc: float | None  # None when phone-vs-server accuracy has a single class
    n_images: int


def choose_threshold(validation: pd.DataFrame, tolerance: float) -> Choice:
    """Pick the threshold with the lowest escalation share within `tolerance` of always-server.

    Candidates are each distinct positive phone `image_score` plus one value just above the
    maximum (escalate everything, which always qualifies). Zero is never a candidate: a result
    with no detections always counts as unconfident. Ties on share go to the higher threshold.
    """
    n = len(validation)
    if n == 0:
        raise ValueError("no validation records to tune on")
    scores = validation[_PHONE_SCORE].to_numpy(dtype=float)
    phone = validation[_PHONE_ACCURACY].to_numpy(dtype=float)
    server = validation[_SERVER_ACCURACY].to_numpy(dtype=float)

    order = np.argsort(scores, kind="stable")
    sorted_scores = scores[order]
    # Prefix sums over images sorted by score: the first k images are the ones escalated.
    server_prefix = np.concatenate(([0.0], np.cumsum(server[order])))
    phone_prefix = np.concatenate(([0.0], np.cumsum(phone[order])))

    values, first_index = np.unique(sorted_scores, return_index=True)
    # A threshold of 0 would keep every no-detection image (score 0) local; those must escalate.
    positive = values > 0
    thresholds = np.append(values[positive], np.nextafter(values[-1], np.inf))
    escalated = np.append(first_index[positive], n)  # images with score < threshold
    cascade_accuracy = (server_prefix[escalated] + phone_prefix[n] - phone_prefix[escalated]) / n
    server_accuracy = float(server.mean())

    qualifies = cascade_accuracy >= server_accuracy - tolerance
    best = _pick(thresholds, escalated / n, qualifies)
    return Choice(
        threshold=float(thresholds[best]),
        escalation_share=float(escalated[best] / n),
        cascade_accuracy=float(cascade_accuracy[best]),
        local_accuracy=float(phone.mean()),
        server_accuracy=server_accuracy,
        validation_auc=_auc(scores, phone >= server),
        n_images=n,
    )


def _pick(
    thresholds: npt.NDArray[np.float64],
    shares: npt.NDArray[np.float64],
    qualifies: npt.NDArray[np.bool_],
) -> int:
    """Index of the qualifying candidate with the lowest share; the higher threshold wins ties."""
    indices = np.flatnonzero(qualifies)
    return int(max(indices, key=lambda i: (-shares[i], thresholds[i])))


def _auc(scores: npt.NDArray[np.float64], phone_is_enough: npt.NDArray[np.bool_]) -> float | None:
    if phone_is_enough.all() or not phone_is_enough.any():
        return None
    return float(roc_auc_score(phone_is_enough, scores))


def load_validation(engine: Engine) -> pd.DataFrame:
    """Validation records only; the test split is never read during tuning."""
    return read_records(engine, VALIDATION_SPLIT)


def format_report(choice: Choice) -> str:
    auc = "n/a (single class)" if choice.validation_auc is None else f"{choice.validation_auc:.4f}"
    return "\n".join(
        [
            f"validation images:        {choice.n_images}",
            f"threshold:                {choice.threshold!r}",
            f"escalation share:         {choice.escalation_share:.4f}",
            f"accuracy always-local:    {choice.local_accuracy:.4f}",
            f"accuracy always-server:   {choice.server_accuracy:.4f}",
            f"accuracy cascade:         {choice.cascade_accuracy:.4f}",
            f"ROC AUC (score vs phone >= server): {auc}",
        ]
    )


def tracked_metrics(choice: Choice) -> dict[str, float]:
    """The `Choice` fields as MLflow metrics; the AUC is omitted when it is undefined."""
    metrics = {
        "validation_threshold": choice.threshold,
        "validation_escalation_share": choice.escalation_share,
        "validation_accuracy_local": choice.local_accuracy,
        "validation_accuracy_server": choice.server_accuracy,
        "validation_accuracy_cascade": choice.cascade_accuracy,
    }
    if choice.validation_auc is not None:
        metrics["validation_auc"] = choice.validation_auc
    return metrics


def main() -> None:
    load_dotenv(config.COCO_DIR.parents[1] / ".env")
    validation = load_validation(get_engine())
    choice = choose_threshold(validation, config.ACCURACY_TOLERANCE)
    if choice.validation_auc is None:
        raise ValueError("validation AUC is undefined: phone accuracy >= server is a single class")
    detection_config.write_cascade(
        config.DETECTION_CONFIG_PATH,
        threshold=choice.threshold,
        split_seed=config.SPLIT_SEED,
        tolerance=config.ACCURACY_TOLERANCE,
        chosen_on=date.today(),
        validation_auc=choice.validation_auc,
    )
    print(format_report(choice))

    params = {
        "tolerance": config.ACCURACY_TOLERANCE,
        "seed": config.SPLIT_SEED,
        "chosen_on": date.today().isoformat(),
        "n_validation_images": choice.n_images,
    }
    with tracking.run("cascade-tune", params, experiment=EXPERIMENT_NAME) as handle:
        tracking.log_metrics(handle, tracked_metrics(choice))


if __name__ == "__main__":
    main()
