"""Read the live-evaluation scan rows from `detection_scans`."""

import pandas as pd
from common.models import DetectionScan
from sqlalchemy import Engine, select


def read_scans(engine: Engine) -> pd.DataFrame:
    """Return every `DetectionScan` row, one column per model field, oldest first.

    The explicit order keeps bootstrap intervals reproducible (they resample by index).
    """
    with engine.connect() as connection:
        query = select(DetectionScan).order_by(DetectionScan.recorded_at, DetectionScan.id)
        return pd.read_sql(query, connection)
