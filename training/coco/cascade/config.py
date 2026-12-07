"""Shared settings for the detection cascade: preprocessing, postprocess, split and paths.

One committed source of truth. The export step writes these into
`app/assets/models/detection.json`, which the server and the phone read, so no
setting is repeated by hand elsewhere.
"""

from __future__ import annotations

from pathlib import Path

INPUT_SIZE = 640
CONF_THRESHOLD = 0.25
IOU_THRESHOLD = 0.7
MAX_DETECTIONS = 300
PAD_VALUE = 114

SPLIT_SEED = 42
ACCURACY_TOLERANCE = 0.01
NUM_SAMPLES = 24
DATASET_NAME = "coco_val2017"

PHONE_MODEL_NAME = "yolov8n"
SERVER_MODEL_NAME = "yolov8x"

_TRAINING_DIR = Path(__file__).resolve().parents[2]
_REPO_DIR = _TRAINING_DIR.parent

MODELS_DIR = _TRAINING_DIR / "models"
PHONE_WEIGHTS_PATH = MODELS_DIR / f"{PHONE_MODEL_NAME}.pt"
SERVER_WEIGHTS_PATH = MODELS_DIR / f"{SERVER_MODEL_NAME}.pt"

COCO_DIR = _TRAINING_DIR / "data" / "coco"
IMAGES_DIR = COCO_DIR / "val2017"
ANNOTATIONS_PATH = COCO_DIR / "annotations" / "instances_val2017.json"

APP_ASSETS_DIR = _REPO_DIR / "app" / "assets" / "models"
SAMPLES_DIR = _REPO_DIR / "app" / "assets" / "coco-samples"
DETECTION_CONFIG_PATH = APP_ASSETS_DIR / "detection.json"
