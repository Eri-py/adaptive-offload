"""Environment-driven server configuration with repo-relative defaults."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

_SERVER_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = _SERVER_DIR.parent

SERVER_ENV_PATH = _SERVER_DIR / ".env"
DATABASE_ENV_PATH = _REPO_ROOT / "database" / ".env"

# load_dotenv never overrides set vars, so order is precedence: shell > server/.env > database/.env.
load_dotenv(SERVER_ENV_PATH)
load_dotenv(DATABASE_ENV_PATH)


@dataclass(frozen=True)
class Settings:
    """Paths the server needs at startup."""

    large_checkpoint: Path
    species_labels: Path
    detection_weights: Path
    detection_config: Path


def load_settings() -> Settings:
    """Reads the environment at call time so tests can monkeypatch it.

    `.env` is loaded once at import, so editing it needs a process restart.
    """
    return Settings(
        large_checkpoint=Path(
            os.environ.get(
                "BIRDS_LARGE_CHECKPOINT", str(_REPO_ROOT / "training/models/birds/large.pt")
            )
        ),
        species_labels=Path(
            os.environ.get(
                "BIRDS_SPECIES_LABELS",
                str(_REPO_ROOT / "app/assets/models/cub200-species.json"),
            )
        ),
        detection_weights=Path(
            os.environ.get("DETECTION_WEIGHTS", str(_REPO_ROOT / "training/models/yolov8x.pt"))
        ),
        detection_config=Path(
            os.environ.get("DETECTION_CONFIG", str(_REPO_ROOT / "app/assets/models/detection.json"))
        ),
    )
