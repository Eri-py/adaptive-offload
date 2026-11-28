"""Request/response models for the scan-record endpoint."""

from pydantic import BaseModel


class ScanRecordRequest(BaseModel):
    """One routed photo scan as reported by the phone; mirrors `ScanRecord` minus id/recorded_at.

    `budget_ms` null means the user chose no budget; `predicted_offload_ms` null means no
    offload estimate existed at decision time. `total_waited_ms` is the user-visible wait,
    including a failed offload plus any fallback run.
    """

    budget_ms: float | None = None
    predicted_offload_ms: float | None = None
    estimate_age_ms: float | None = None
    estimate_samples: int
    payload_bytes: int
    chosen_path: str
    offload_attempted: bool
    offload_failed: bool
    fell_back_to_local: bool
    failure_reason: str | None = None
    total_waited_ms: float
    budget_met: bool
    chosen_predicted_label: int | None = None
    chosen_predicted_name: str | None = None
    chosen_max_probability: float | None = None
    chosen_top2_margin: float | None = None
    chosen_latency_ms: float | None = None
    chosen_model_ms: float | None = None
    chosen_correct: bool | None = None
    other_path_recorded: bool
    other_predicted_label: int | None = None
    other_predicted_name: str | None = None
    other_max_probability: float | None = None
    other_top2_margin: float | None = None
    other_latency_ms: float | None = None
    other_correct: bool | None = None
    true_label: int | None = None
    true_species: str | None = None
    photo_source: str
    photo_file: str | None = None
    classify_request_id: str | None = None


class ScanRecordResponse(BaseModel):
    """The stored scan record's id."""

    id: str
