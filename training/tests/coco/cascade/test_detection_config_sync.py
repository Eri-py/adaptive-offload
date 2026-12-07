"""The committed detection.json must agree with config.py, or the pipelines diverge."""

from __future__ import annotations

from coco.cascade import config, detection_config

_COCO_CLASS_COUNT = 80


def test_committed_detection_json_matches_config_constants() -> None:
    committed = detection_config.read(config.DETECTION_CONFIG_PATH)

    assert committed.input_size == config.INPUT_SIZE
    assert committed.conf_threshold == config.CONF_THRESHOLD
    assert committed.iou_threshold == config.IOU_THRESHOLD
    assert committed.max_detections == config.MAX_DETECTIONS
    assert committed.pad_value == config.PAD_VALUE
    assert len(committed.class_names) == _COCO_CLASS_COUNT
