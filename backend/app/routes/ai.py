from fastapi import APIRouter, HTTPException
from typing import Optional, Dict, Any
from ..database import SessionLocal
from .. import models
from .. import ai as ai_pkg

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status")
def ai_status():
    # report whether sklearn is available and model cache info
    try:
        models_info = []
        try:
            cache = getattr(ai_pkg, "_analyzer").models
        except Exception:
            cache = {}
        for sensor_id, entry in cache.items():
            model, trained_at = entry
            models_info.append({"sensor_id": sensor_id, "trained_at": trained_at.isoformat() if trained_at else None, "has_model": model is not None})
        return {"model_available": True, "models": models_info}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze")
def ai_analyze(payload: Dict[str, Any]):
    """Analyze a reading payload or by reading_id.

    Payload options:
    - {"reading_id": 123}
    - or full reading: {"sensor_id": "S1", "timestamp": "...", "flow_rate": 12.3, "pressure_bar": 1.2, "tank_level": 50.0}
    """
    db = SessionLocal()
    try:
        reading = None
        if "reading_id" in payload:
            rid = int(payload["reading_id"])
            reading = db.query(models.SensorReading).get(rid)
            if not reading:
                raise HTTPException(status_code=404, detail="reading not found")
        else:
            # build a transient SensorReading object
            sensor_id = payload.get("sensor_id")
            if sensor_id is None:
                raise HTTPException(status_code=400, detail="sensor_id required")
            s = db.query(models.Sensor).filter(models.Sensor.sensor_id == sensor_id).first()
            if not s:
                raise HTTPException(status_code=404, detail="sensor not found")
            reading = models.SensorReading(
                sensor_id=s.id,
                building_id=s.building_id,
                zone_id=s.zone_id,
                timestamp=payload.get("timestamp"),
                flow_rate=payload.get("flow_rate"),
                pressure_bar=payload.get("pressure_bar"),
                tank_level=payload.get("tank_level"),
            )
        result = ai_pkg.analyze_reading(db, reading)
        return result
    finally:
        db.close()
