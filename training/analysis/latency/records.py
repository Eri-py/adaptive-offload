"""Read the calibration scan rows from `detection_scans`."""

import pandas as pd
from common.models import DetectionScan
from sqlalchemy import Engine, select

CALIBRATION_SOURCE = "calibration"


def read_calibration_scans(engine: Engine) -> pd.DataFrame:
    """Return the usable calibration rows, oldest first.

    Usable means a calibration photo with a measured round trip, ping and idle gap.
    The explicit order makes the earliest-first train/test split reproducible.
    """
    with engine.connect() as connection:
        query = (
            select(DetectionScan)
            .where(
                DetectionScan.photo_source == CALIBRATION_SOURCE,
                DetectionScan.server_round_trip_ms.is_not(None),
                DetectionScan.ping_ms.is_not(None),
                DetectionScan.idle_ms.is_not(None),
            )
            .order_by(DetectionScan.recorded_at, DetectionScan.id)
        )
        return pd.read_sql(query, connection)
