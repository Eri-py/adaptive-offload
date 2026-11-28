"""Request/response models for the scan-record endpoint."""

from typing import Literal

from pydantic import BaseModel


class ScanRecordRequest(BaseModel):
    """One routed photo scan as reported by the phone; mirrors `ScanRecord` minus id/recorded_at.

    `budget_ms` null means the user chose no budget; `predicted_offload_ms` null means no
    offload estimate existed at decision time. `total_waited_ms` is the user-visible wait,
    including a failed offload plus any fallback run; it excludes the ~16-33 ms paint yield
    before a local run or fallback, so a borderline `budget_met` can be optimistic by that much.
    `chosen_path` is the routing decision; when
    `fell_back_to_local` is true every `chosen_*` measurement and prediction describes the
    on-device fallback, so offload-path analysis must filter `AND NOT fell_back_to_local`.
    """

    budget_ms: float | None = None
    predicted_offload_ms: float | None = None
    estimate_age_ms: float | None = None
    estimate_samples: int
    estimate_offload_samples: int
    estimate_probe_samples: int
    probe_allowance_ms: float
    payload_bytes: int
    chosen_path: Literal["local", "offload"]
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
    photo_source: Literal["camera", "library", "sample"]
    photo_file: str | None = None
    classify_request_id: str | None = None


class ScanRecordResponse(BaseModel):
    """The stored scan record's id."""

    id: str
