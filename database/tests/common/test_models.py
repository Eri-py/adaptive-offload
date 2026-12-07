"""Round-trip test for the shared ORM models against real Postgres.

Runs against a fresh, disposable database per test (see `tests/conftest.py`'s
`postgres_engine` fixture) rather than SQLite — SQLite's dialect differs
enough on native `ENUM`, JSON columns, and FK enforcement to not be
trustworthy here.
"""

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from common.models import (
    BirdPrediction,
    ClassifyRequest,
    DetectionPrediction,
    DetectionScan,
    DetectRequest,
    FrameFeatures,
    Label,
    ModelInference,
    SceneComplexity,
    SimulationResult,
    SimulationRun,
)


def test_round_trips_all_tables(postgres_engine: Engine) -> None:
    with Session(postgres_engine) as session:
        run = SimulationRun(
            run_id="run-1",
            dataset="coco_val2017",
            preset_name="baseline",
            frame_count=500,
            condition_vector_count=50,
            condition_ranges={"bandwidth_mbps": [0.5, 100.0], "device_load_pct": [0.0, 100.0]},
            seed=42,
            lambda_value=0.1,
        )
        result = SimulationResult(
            run_id="run-1",
            frame_id="000000000139.jpg",
            network_bandwidth_mbps=12.5,
            network_latency_ms=80.0,
            network_packet_loss_pct=1.5,
            device_load_pct=40.0,
            local_latency_ms=120.0,
            local_accuracy=0.82,
            offload_latency_ms=200.0,
            offload_accuracy=0.91,
            label=Label.OFFLOAD,
        )
        complexity = SceneComplexity(
            dataset="coco_val2017",
            file_name="000000000139.jpg",
            scene_complexity=0.37,
        )
        inference = ModelInference(
            dataset="coco_val2017",
            file_name="000000000139.jpg",
            model_path=Label.LOCAL,
            latency_ms=45.0,
            accuracy=0.88,
        )
        features = FrameFeatures(
            dataset="coco_val2017",
            file_name="000000000139.jpg",
            sharpness=120.5,
            brightness=0.42,
            contrast=0.18,
            colorfulness=35.7,
            entropy=6.9,
            detection_count=3,
            max_confidence=0.91,
            mean_confidence=0.74,
            min_confidence=0.55,
            mean_box_area=0.12,
            min_box_area=0.03,
        )
        prediction = BirdPrediction(
            dataset="nabirds",
            photo_id="photo-1",
            model_name="mobilenet",
            split="test",
            true_label=12,
            predicted_label=12,
            is_correct=True,
            max_probability=0.93,
            top2_margin=0.71,
            training_run_id=None,
        )
        classify_request = ClassifyRequest(
            id="request-1",
            payload_bytes=2048,
            was_transformed=True,
            predicted_label=7,
            predicted_name="Species 7",
            max_probability=0.88,
            top2_margin=0.41,
            compute_ms=12.5,
            total_ms=30.25,
        )

        detection = DetectionPrediction(
            dataset="coco_val2017",
            image_id="000000000139.jpg",
            model_name="yolo",
            split="val",
            detections=[
                {
                    "class_index": 0,
                    "class_name": "person",
                    "confidence": 0.9,
                    "box": [1.0, 2.0, 30.0, 40.0],
                }
            ],
            image_score=0.9,
            accuracy=0.75,
            num_ground_truth=2,
            compute_ms=33.5,
        )
        detect_request = DetectRequest(
            id="detect-1",
            payload_bytes=4096,
            image_width=640,
            image_height=480,
            num_detections=1,
            image_score=0.9,
            compute_ms=20.0,
            total_ms=45.5,
        )

        detection_scan = DetectionScan(
            id="scan-1",
            photo_source="sample",
            sample_image_id=139,
            image_width=640,
            image_height=480,
            payload_bytes=51200,
            image_score=0.4,
            threshold=0.6,
            budget_ms=500.0,
            phone_ms=80.0,
            remaining_budget_ms=420.0,
            predicted_round_trip_ms=210.0,
            estimate_age_ms=1500.0,
            estimate_samples=5,
            estimate_offload_samples=3,
            estimate_probe_samples=2,
            probe_allowance_ms=50.0,
            path="server",
            reason="fits",
            escalation_failed=False,
            phone_prepare_ms=12.0,
            phone_decode_ms=20.0,
            phone_model_ms=50.0,
            phone_postprocess_ms=10.0,
            server_round_trip_ms=200.0,
            server_compute_ms=40.0,
            server_request_id="detect-1",
            total_wait_ms=290.0,
            budget_met=True,
            phone_detections=2,
            phone_found=1,
            server_detections=3,
            server_image_score=0.9,
            server_found=2,
            known_objects=3,
            other_path_recorded=False,
        )

        # No ORM `relationship()` links these two mappers, so the unit of work
        # won't infer insert order from the `run_id` FK on its own — flush the
        # parent row first. Postgres enforces this FK; SQLite (the old fixture)
        # silently didn't, which is exactly the dialect gap this switch closes.
        session.add(run)
        session.flush()
        session.add_all(
            [
                result,
                complexity,
                inference,
                features,
                prediction,
                classify_request,
                detection,
                detect_request,
                detection_scan,
            ]
        )
        session.commit()

    with Session(postgres_engine) as session:
        fetched_run = session.get(SimulationRun, "run-1")
        assert fetched_run is not None
        assert fetched_run.dataset == "coco_val2017"
        assert fetched_run.preset_name == "baseline"
        assert fetched_run.frame_count == 500
        assert fetched_run.condition_vector_count == 50
        assert fetched_run.condition_ranges == {
            "bandwidth_mbps": [0.5, 100.0],
            "device_load_pct": [0.0, 100.0],
        }
        assert fetched_run.seed == 42
        assert fetched_run.lambda_value == 0.1
        assert fetched_run.created_at is not None

        fetched_results = session.query(SimulationResult).all()
        assert len(fetched_results) == 1
        fetched_result = fetched_results[0]
        assert fetched_result.run_id == "run-1"
        assert fetched_result.frame_id == "000000000139.jpg"
        assert fetched_result.network_bandwidth_mbps == 12.5
        assert fetched_result.network_latency_ms == 80.0
        assert fetched_result.network_packet_loss_pct == 1.5
        assert fetched_result.device_load_pct == 40.0
        assert fetched_result.local_latency_ms == 120.0
        assert fetched_result.local_accuracy == 0.82
        assert fetched_result.offload_latency_ms == 200.0
        assert fetched_result.offload_accuracy == 0.91
        assert fetched_result.label == Label.OFFLOAD
        assert fetched_result.created_at is not None

        fetched_complexity = session.get(SceneComplexity, ("coco_val2017", "000000000139.jpg"))
        assert fetched_complexity is not None
        assert fetched_complexity.scene_complexity == 0.37
        assert fetched_complexity.computed_at is not None

        fetched_inference = session.get(
            ModelInference, ("coco_val2017", "000000000139.jpg", Label.LOCAL)
        )
        assert fetched_inference is not None
        assert fetched_inference.latency_ms == 45.0
        assert fetched_inference.accuracy == 0.88
        assert fetched_inference.computed_at is not None

        fetched_features = session.get(FrameFeatures, ("coco_val2017", "000000000139.jpg"))
        assert fetched_features is not None
        assert fetched_features.sharpness == 120.5
        assert fetched_features.brightness == 0.42
        assert fetched_features.contrast == 0.18
        assert fetched_features.colorfulness == 35.7
        assert fetched_features.entropy == 6.9
        assert fetched_features.detection_count == 3
        assert fetched_features.max_confidence == 0.91
        assert fetched_features.mean_confidence == 0.74
        assert fetched_features.min_confidence == 0.55
        assert fetched_features.mean_box_area == 0.12
        assert fetched_features.min_box_area == 0.03
        assert fetched_features.computed_at is not None

        fetched_prediction = session.get(BirdPrediction, ("nabirds", "photo-1", "mobilenet"))
        assert fetched_prediction is not None
        assert fetched_prediction.split == "test"
        assert fetched_prediction.true_label == 12
        assert fetched_prediction.predicted_label == 12
        assert fetched_prediction.is_correct is True
        assert fetched_prediction.max_probability == 0.93
        assert fetched_prediction.top2_margin == 0.71
        assert fetched_prediction.training_run_id is None
        assert fetched_prediction.computed_at is not None

        fetched_request = session.get(ClassifyRequest, "request-1")
        assert fetched_request is not None
        assert fetched_request.requested_at is not None
        assert fetched_request.payload_bytes == 2048
        assert fetched_request.was_transformed is True
        assert fetched_request.predicted_label == 7
        assert fetched_request.predicted_name == "Species 7"
        assert fetched_request.max_probability == 0.88
        assert fetched_request.top2_margin == 0.41
        assert fetched_request.compute_ms == 12.5
        assert fetched_request.total_ms == 30.25

        fetched_detection = session.get(
            DetectionPrediction, ("coco_val2017", "000000000139.jpg", "yolo")
        )
        assert fetched_detection is not None
        assert fetched_detection.split == "val"
        assert fetched_detection.detections[0]["box"] == [1.0, 2.0, 30.0, 40.0]
        assert fetched_detection.image_score == 0.9
        assert fetched_detection.accuracy == 0.75
        assert fetched_detection.num_ground_truth == 2
        assert fetched_detection.compute_ms == 33.5
        assert fetched_detection.computed_at is not None

        fetched_detect_request = session.get(DetectRequest, "detect-1")
        assert fetched_detect_request is not None
        assert fetched_detect_request.requested_at is not None
        assert fetched_detect_request.payload_bytes == 4096
        assert fetched_detect_request.image_width == 640
        assert fetched_detect_request.image_height == 480
        assert fetched_detect_request.num_detections == 1
        assert fetched_detect_request.image_score == 0.9
        assert fetched_detect_request.compute_ms == 20.0
        assert fetched_detect_request.total_ms == 45.5

        fetched_scan = session.get(DetectionScan, "scan-1")
        assert fetched_scan is not None
        assert fetched_scan.recorded_at is not None
        assert fetched_scan.photo_source == "sample"
        assert fetched_scan.sample_image_id == 139
        assert fetched_scan.budget_ms == 500.0
        assert fetched_scan.predicted_round_trip_ms == 210.0
        assert fetched_scan.path == "server"
        assert fetched_scan.reason == "fits"
        assert fetched_scan.escalation_failed is False
        assert fetched_scan.failure_kind is None
        assert fetched_scan.phone_decode_ms == 20.0
        assert fetched_scan.server_request_id == "detect-1"
        assert fetched_scan.budget_met is True
        assert fetched_scan.server_found == 2
        assert fetched_scan.known_objects == 3
        assert fetched_scan.other_path_recorded is False
        assert fetched_scan.other_path_failure is None
