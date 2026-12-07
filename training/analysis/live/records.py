"""Read the live-evaluation scan rows from `detection_scans`."""

import pandas as pd
from common.models import DetectionScan
from sqlalchemy import Engine, select


def read_scans(engine: Engine) -> pd.DataFrame:
    """Return every `DetectionScan` row, one column per model field."""
    with engine.connect() as connection:
        return pd.read_sql(select(DetectionScan), connection)
