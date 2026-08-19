from datetime import datetime, timedelta, timezone
from typing import List, Dict
from ...models import SensorReading
from ...database import SessionLocal


def get_recent_readings(db, sensor_db_id: int, minutes: int = 30, end_time: datetime = None):
    # use timezone-aware UTC; allow specifying an end_time (useful for historical analysis)
    if end_time is None:
        end_time = datetime.now(timezone.utc)
    since = end_time - timedelta(minutes=minutes)
    return (
        db.query(SensorReading)
        .filter(SensorReading.sensor_id == sensor_db_id, SensorReading.timestamp >= since, SensorReading.timestamp <= end_time)
        .order_by(SensorReading.timestamp.asc())
        .all()
    )


def compute_baseline_flow(readings: List[SensorReading]) -> float:
    vals = [r.flow_rate for r in readings if r.flow_rate is not None]
    if not vals:
        return 0.0
    return sum(vals) / len(vals)
