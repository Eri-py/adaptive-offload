from __future__ import annotations

from sqlalchemy import Engine

from coco.cascade import config
from coco.cascade.store import ImageRecord, read_records, write_records

_DET = {"class_index": 0, "class_name": "person", "confidence": 0.9, "box": [1.0, 2.0, 3.0, 4.0]}


def _record(image_id: int, score: float = 0.5, num_gt: int = 2) -> ImageRecord:
    return ImageRecord(image_id, [_DET], score, 0.5, num_gt, 3.0)


def _write(engine: Engine, split: str, model: str, records: list[ImageRecord]) -> None:
    write_records(engine, config.DATASET_NAME, split, model, records)


def test_round_trips_one_row_per_image_with_per_model_columns(postgres_engine: Engine) -> None:
    _write(postgres_engine, "validation", "yolov8n", [_record(10, 0.1), _record(2, 0.2)])
    _write(postgres_engine, "validation", "yolov8x", [_record(2, 0.8), _record(10, 0.9)])

    frame = read_records(postgres_engine, "validation")

    assert frame["image_id"].tolist() == [2, 10]
    assert frame["yolov8n_image_score"].tolist() == [0.2, 0.1]
    assert frame["yolov8x_image_score"].tolist() == [0.8, 0.9]
    assert frame["num_ground_truth"].tolist() == [2, 2]
    assert frame["yolov8x_detections"].iloc[0] == [_DET]
    assert set(frame["split"]) == {"validation"}
    assert {"yolov8n_accuracy", "yolov8n_compute_ms"} <= set(frame.columns)


def test_rewrite_replaces_only_that_split_and_model(postgres_engine: Engine) -> None:
    _write(postgres_engine, "validation", "yolov8n", [_record(1), _record(2)])
    _write(postgres_engine, "validation", "yolov8x", [_record(1), _record(2)])
    _write(postgres_engine, "test", "yolov8n", [_record(3)])
    _write(postgres_engine, "test", "yolov8x", [_record(3)])

    _write(postgres_engine, "validation", "yolov8n", [_record(2, score=0.99)])

    validation = read_records(postgres_engine, "validation")
    assert validation["image_id"].tolist() == [2]  # image 1 lost its yolov8n row, so is dropped
    assert validation["yolov8n_image_score"].tolist() == [0.99]
    assert validation["yolov8x_image_score"].tolist() == [0.5]
    assert len(read_records(postgres_engine, "test")) == 1


def test_empty_split_reads_as_empty_frame(postgres_engine: Engine) -> None:
    assert read_records(postgres_engine, "test").empty
