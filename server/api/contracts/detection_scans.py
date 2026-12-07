"""Request/response models for the detection-scan-record endpoint."""

from typing import Literal

from pydantic import BaseModel


class DetectionScanRequest(BaseModel):
    """One routed detection scan as reported by the phone; mirrors `DetectionScan` minus
    id/recorded_at.

    `budget_ms` null means the user chose no budget. `path` is where the shown answer came
    from (phone, server, or phone_kept when the escalation failed or lost); `reason` is why the
    rule chose it. The `server_*` columns are null when the server did not run, and
    `other_path_recorded` marks a counterfactual server run of the path not taken. The
    `ping_ms`/`idle_ms`/`estimator`/`estimator_model_id` describe the round-trip estimate's
    inputs and source; they are null from older phones. `photo_source` "calibration" marks
    records from the latency-calibration run. The `*_found` and `known_objects` counts are only
    set for samples, which have ground truth.
    """

    photo_source: Literal["sample", "camera", "library", "calibration"]
    sample_image_id: int | None = None
    image_width: int
    image_height: int
    payload_bytes: int

    image_score: float
    threshold: float
    budget_ms: float | None = None
    phone_ms: float
    remaining_budget_ms: float | None = None
    predicted_round_trip_ms: float | None = None
    estimate_age_ms: float | None = None
    ping_ms: float | None = None
    idle_ms: float | None = None
    estimator: Literal["model", "fallback"] | None = None
    estimator_model_id: str | None = None
    estimate_samples: int
    estimate_offload_samples: int
    estimate_probe_samples: int
    probe_allowance_ms: float

    path: Literal["phone", "server", "phone_kept"]
    reason: Literal["confident", "fits", "no_budget", "over_budget", "no_estimate", "server_failed"]
    escalation_failed: bool
    failure_kind: str | None = None
    failure_message: str | None = None

    phone_prepare_ms: float
    phone_decode_ms: float
    phone_model_ms: float
    phone_postprocess_ms: float

    server_round_trip_ms: float | None = None
    server_compute_ms: float | None = None
    server_request_id: str | None = None

    total_wait_ms: float
    budget_met: bool

    phone_detections: int
    phone_found: int | None = None
    server_detections: int | None = None
    server_image_score: float | None = None
    server_found: int | None = None
    known_objects: int | None = None

    other_path_recorded: bool
    other_path_failure: str | None = None


class DetectionScanResponse(BaseModel):
    """The stored detection scan's id."""

    id: str
