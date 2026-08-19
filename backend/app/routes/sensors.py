import os
from fastapi import APIRouter, HTTPException, Query
from datetime import datetime, timezone, timedelta
from typing import List
from ..database import SessionLocal
from .. import models

router = APIRouter(prefix="/sensors", tags=["sensors"]) 
TANK_CAPACITY_LITERS = float(os.getenv("TANK_CAPACITY_LITERS", "10000"))


def calculate_available_water_liters(tank_level_percent: float | None, capacity_liters: float = TANK_CAPACITY_LITERS) -> float:
    if tank_level_percent is None:
        return 0.0
    percent = max(0.0, min(100.0, float(tank_level_percent)))
    return max(0.0, float(capacity_liters) * (percent / 100.0))


@router.get("/", summary="List sensors with last reading")
def list_sensors():
    db = SessionLocal()
    try:
        sensors = db.query(models.Sensor).all()
        out = []
        for s in sensors:
            rows = (
                db.query(models.SensorReading)
                .filter(models.SensorReading.sensor_id == s.id)
                .order_by(models.SensorReading.timestamp.desc())
                .all()
            )
            latest_by_metric = {}
            latest_timestamp = None
            for row in rows:
                if latest_timestamp is None and row.timestamp is not None:
                    latest_timestamp = row.timestamp
                for metric in ["flow_rate", "tank_level", "pressure_bar", "temperature_c"]:
                    value = getattr(row, metric, None)
                    if value is not None and metric not in latest_by_metric:
                        latest_by_metric[metric] = value

            last_obj = None
            online = False
            tank_level_percent = latest_by_metric.get("tank_level")
            if rows:
                last = rows[0]
                last_obj = {
                    "timestamp": last.timestamp.isoformat() if last.timestamp else None,
                    "flow_rate": latest_by_metric.get("flow_rate"),
                    "tank_level": tank_level_percent,
                    "pressure_bar": latest_by_metric.get("pressure_bar"),
                    "temperature_c": latest_by_metric.get("temperature_c"),
                    "tank_capacity_liters": TANK_CAPACITY_LITERS,
                    "available_water_liters": calculate_available_water_liters(tank_level_percent, TANK_CAPACITY_LITERS),
                }
                try:
                    online = (datetime.now(timezone.utc) - last.timestamp) < timedelta(minutes=2) if last.timestamp else False
                except Exception:
                    online = False
            out.append({
                "sensor_id": s.sensor_id,
                "name": s.name,
                "building_id": s.building_id,
                "zone_id": s.zone_id,
                "tank_capacity_liters": TANK_CAPACITY_LITERS,
                "tank_level_percent": tank_level_percent,
                "available_water_liters": calculate_available_water_liters(tank_level_percent, TANK_CAPACITY_LITERS),
                "last_reading": last_obj,
                "online": online,
            })
        return out
    finally:
        db.close()


@router.get("/{sensor_id}/readings", summary="Get recent readings for a sensor")
def get_readings(sensor_id: str, limit: int = Query(100, ge=1, le=1000)):
    db = SessionLocal()
    try:
        s = db.query(models.Sensor).filter_by(sensor_id=sensor_id).first()
        if not s:
            raise HTTPException(status_code=404, detail="Sensor not found")
        rows = (
            db.query(models.SensorReading)
            .filter(models.SensorReading.sensor_id == s.id)
            .order_by(models.SensorReading.timestamp.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                "flow_rate": r.flow_rate,
                "tank_level": r.tank_level,
                "pressure_bar": r.pressure_bar,
                "temperature_c": r.temperature_c,
            }
            for r in rows
        ]
    finally:
        db.close()
