"""Shared ORM models for the data-gen simulator and (later) the offload API.

Ten tables, all owned here per `.claude/coding-guidelines.md`'s Database
section: `simulation_runs` (one row per simulator invocation, holding the
resolved config snapshot), `simulation_results` (one row per frame ×
condition pair, FK'd to its run), `scene_complexity` (one row per frame,
computed once and reused across runs), `model_inference` (one row per
(dataset, frame, model) triple, caching real inference results),
`frame_features` (one row per (dataset, frame), holding candidate router
features), `bird_predictions` (one row per (dataset, photo, model),
holding per-photo classifier predictions), and `classify_requests` (one row
per request served by the bird-classification endpoint), and `scan_records`
(one row per photo scan routed on the phone), `detection_predictions`
(one row per (dataset, image, model), holding cached detections and their
accuracy), and `detect_requests` (one row per request served by the detection
endpoint).
"""

import enum
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Enum, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utcnow() -> datetime:
    """Timezone-aware UTC now, used as a Python-side default for timestamp columns."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Declarative base shared by every table in this module."""


class Label(enum.Enum):
    """Which path a `SimulationResult` row's computed win/loss label favors."""

    LOCAL = "local"
    OFFLOAD = "offload"


class SimulationRun(Base):
    """One row per simulator invocation, snapshotting the config that produced it."""

    __tablename__ = "simulation_runs"

    run_id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset: Mapped[str] = mapped_column(String, nullable=False)
    preset_name: Mapped[str] = mapped_column(String, nullable=False)
    frame_count: Mapped[int] = mapped_column(Integer, nullable=False)
    condition_vector_count: Mapped[int] = mapped_column(Integer, nullable=False)
    condition_ranges: Mapped[dict[str, list[float]]] = mapped_column(JSON, nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    lambda_value: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class SimulationResult(Base):
    """One row per (frame, condition-vector) pair produced by a simulator run."""

    __tablename__ = "simulation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        String, ForeignKey("simulation_runs.run_id"), nullable=False
    )
    frame_id: Mapped[str] = mapped_column(String, nullable=False)
    network_bandwidth_mbps: Mapped[float] = mapped_column(Float, nullable=False)
    network_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    network_packet_loss_pct: Mapped[float] = mapped_column(Float, nullable=False)
    device_load_pct: Mapped[float] = mapped_column(Float, nullable=False)
    local_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    local_accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    offload_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    offload_accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    label: Mapped[Label] = mapped_column(Enum(Label), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class SceneComplexity(Base):
    """One row per (dataset, file_name), computed once and reused across runs."""

    __tablename__ = "scene_complexity"

    dataset: Mapped[str] = mapped_column(String, primary_key=True)
    file_name: Mapped[str] = mapped_column(String, primary_key=True)
    scene_complexity: Mapped[float] = mapped_column(Float, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ModelInference(Base):
    """One row per (dataset, frame, model) triple, caching real inference results."""

    __tablename__ = "model_inference"

    dataset: Mapped[str] = mapped_column(String, primary_key=True)
    file_name: Mapped[str] = mapped_column(String, primary_key=True)
    model_path: Mapped[Label] = mapped_column(Enum(Label), primary_key=True)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class FrameFeatures(Base):
    """One row per (dataset, file_name): candidate image and confidence router features."""

    __tablename__ = "frame_features"

    dataset: Mapped[str] = mapped_column(String, primary_key=True)
    file_name: Mapped[str] = mapped_column(String, primary_key=True)
    sharpness: Mapped[float] = mapped_column(Float, nullable=False)
    brightness: Mapped[float] = mapped_column(Float, nullable=False)
    contrast: Mapped[float] = mapped_column(Float, nullable=False)
    colorfulness: Mapped[float] = mapped_column(Float, nullable=False)
    entropy: Mapped[float] = mapped_column(Float, nullable=False)
    detection_count: Mapped[int] = mapped_column(Integer, nullable=False)
    max_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    mean_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    min_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    mean_box_area: Mapped[float] = mapped_column(Float, nullable=False)
    min_box_area: Mapped[float] = mapped_column(Float, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class BirdPrediction(Base):
    """One row per (dataset, photo_id, model_name): a bird classifier's per-photo prediction."""

    __tablename__ = "bird_predictions"

    dataset: Mapped[str] = mapped_column(String, primary_key=True)
    photo_id: Mapped[str] = mapped_column(String, primary_key=True)
    model_name: Mapped[str] = mapped_column(String, primary_key=True)
    split: Mapped[str] = mapped_column(String, nullable=False)
    true_label: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_label: Mapped[int] = mapped_column(Integer, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    max_probability: Mapped[float] = mapped_column(Float, nullable=False)
    top2_margin: Mapped[float] = mapped_column(Float, nullable=False)
    training_run_id: Mapped[str | None] = mapped_column(String, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ClassifyRequest(Base):
    """One row per request served by the bird-classification endpoint.

    `total_ms` is the handler span: from the start of FastAPI dependency resolution (before the
    body is read) to just before this row is inserted. It excludes Starlette receive and routing
    ahead of that point, response serialization and transmission, and the insert itself.
    `compute_ms` is the forward pass only, so `total_ms - compute_ms` covers body read, decode,
    preprocessing and handler overhead, not the full server-side non-compute cost.
    """

    __tablename__ = "classify_requests"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    payload_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    was_transformed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    predicted_label: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_name: Mapped[str] = mapped_column(String, nullable=False)
    max_probability: Mapped[float] = mapped_column(Float, nullable=False)
    top2_margin: Mapped[float] = mapped_column(Float, nullable=False)
    compute_ms: Mapped[float] = mapped_column(Float, nullable=False)
    total_ms: Mapped[float] = mapped_column(Float, nullable=False)


class ScanRecord(Base):
    """One row per photo scan routed on the phone, recording the routing decision and outcome.

    `total_waited_ms` is the user-visible wait: from the moment the photo is ready to route to
    the moment the result is shown, including a failed offload attempt plus any fallback local
    run. It excludes photo preparation (picking, decoding, resizing before routing) and the
    one-frame yield before a local run or a fallback that lets the decision paint (~16-33 ms),
    so `budget_met` can read true for a wait that overshot the budget by about that much.
    `chosen_latency_ms` is the wall time of the path that produced the shown result, as measured
    on the phone; for offload it includes network transfer and server time. `chosen_model_ms` is
    the forward pass only (the model alone, not preprocessing or transfer). The `other_*`
    columns hold the path the router did not choose, when it was also run for comparison.
    `budget_ms` null means the user chose no budget; `predicted_offload_ms` null means no
    offload estimate existed at decision time.

    `chosen_path` records the routing decision. When `fell_back_to_local` is true, every
    `chosen_*` measurement and prediction describes the on-device fallback run, so offload-path
    analysis must filter `AND NOT fell_back_to_local`. `offload_attempted` also describes the
    chosen path: a counterfactual offload shows up as `chosen_path='local'` with
    `other_path_recorded` true. `estimate_samples` is `estimate_offload_samples` plus
    `estimate_probe_samples`; probe samples are health-check times plus `probe_allowance_ms`.
    """

    __tablename__ = "scan_records"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    budget_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    predicted_offload_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimate_age_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimate_samples: Mapped[int] = mapped_column(Integer, nullable=False)
    estimate_offload_samples: Mapped[int] = mapped_column(Integer, nullable=False)
    estimate_probe_samples: Mapped[int] = mapped_column(Integer, nullable=False)
    probe_allowance_ms: Mapped[float] = mapped_column(Float, nullable=False)
    payload_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    chosen_path: Mapped[str] = mapped_column(String, nullable=False)
    offload_attempted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    offload_failed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    fell_back_to_local: Mapped[bool] = mapped_column(Boolean, nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(String, nullable=True)
    total_waited_ms: Mapped[float] = mapped_column(Float, nullable=False)
    budget_met: Mapped[bool] = mapped_column(Boolean, nullable=False)
    chosen_predicted_label: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chosen_predicted_name: Mapped[str | None] = mapped_column(String, nullable=True)
    chosen_max_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    chosen_top2_margin: Mapped[float | None] = mapped_column(Float, nullable=True)
    chosen_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    chosen_model_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    chosen_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    other_path_recorded: Mapped[bool] = mapped_column(Boolean, nullable=False)
    other_predicted_label: Mapped[int | None] = mapped_column(Integer, nullable=True)
    other_predicted_name: Mapped[str | None] = mapped_column(String, nullable=True)
    other_max_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    other_top2_margin: Mapped[float | None] = mapped_column(Float, nullable=True)
    other_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    other_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    true_label: Mapped[int | None] = mapped_column(Integer, nullable=True)
    true_species: Mapped[str | None] = mapped_column(String, nullable=True)
    photo_source: Mapped[str] = mapped_column(String, nullable=False)
    photo_file: Mapped[str | None] = mapped_column(String, nullable=True)
    classify_request_id: Mapped[str | None] = mapped_column(String, nullable=True)


class DetectionPrediction(Base):
    """One cached detection run per (dataset, image, model).

    `detections` is a list of `{class_index, class_name, confidence, box: [x1, y1, x2, y2]}`
    objects with boxes in original-image pixels. `image_score` is the image-level confidence
    the router uses; `accuracy` is scored against `num_ground_truth` ground-truth boxes.
    """

    __tablename__ = "detection_predictions"

    dataset: Mapped[str] = mapped_column(String, primary_key=True)
    image_id: Mapped[str] = mapped_column(String, primary_key=True)
    model_name: Mapped[str] = mapped_column(String, primary_key=True)
    split: Mapped[str] = mapped_column(String, nullable=False)
    detections: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    image_score: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    num_ground_truth: Mapped[int] = mapped_column(Integer, nullable=False)
    compute_ms: Mapped[float] = mapped_column(Float, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class DetectRequest(Base):
    """One row per request served by the object-detection endpoint."""

    __tablename__ = "detect_requests"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    payload_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    image_width: Mapped[int] = mapped_column(Integer, nullable=False)
    image_height: Mapped[int] = mapped_column(Integer, nullable=False)
    num_detections: Mapped[int] = mapped_column(Integer, nullable=False)
    image_score: Mapped[float] = mapped_column(Float, nullable=False)
    compute_ms: Mapped[float] = mapped_column(Float, nullable=False)
    total_ms: Mapped[float] = mapped_column(Float, nullable=False)
