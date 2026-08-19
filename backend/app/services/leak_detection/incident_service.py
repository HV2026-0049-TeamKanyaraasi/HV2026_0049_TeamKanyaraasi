"""Service to create and manage LeakIncident records.

Functions:
- create_or_update_incident(db, detection, reading, sensor_obj)
- resolve_incident(db, incident_id)
- list_active_incidents(db)
- get_incident(db, incident_id)
"""
from datetime import datetime
from typing import Optional

from ...models import LeakIncident, Sensor


def _calculate_priority(severity: int, estimated_loss_liters: float) -> float:
    # Transparent priority: base on severity and loss (scaled), capped
    return float(severity * 10.0 + min(estimated_loss_liters / 100.0, 100.0))


def _estimate_loss_from_rate_lpm(rate_lpm: Optional[float], minutes: float) -> float:
    # rate_lpm is liters per minute
    if rate_lpm is None:
        return 0.0
    return float(rate_lpm) * float(minutes)


def find_active_incident(db, sensor_id: int, detection_type: str) -> Optional[LeakIncident]:
    return (
        db.query(LeakIncident)
        .filter(LeakIncident.sensor_id == sensor_id, LeakIncident.detection_type == detection_type, LeakIncident.status == "active")
        .order_by(LeakIncident.detected_at.desc())
        .first()
    )


def create_or_update_incident(db, detection: dict, reading, sensor_obj: Sensor):
    """Create a new incident or update an existing active one for the same sensor and detection_type.

    detection: dict from rule_engine containing detection_type, severity, estimated_flow_rate, reason
    reading: SensorReading ORM instance
    sensor_obj: Sensor ORM instance
    """
    det_type = detection.get("detection_type")
    severity = int(detection.get("severity", 1))
    est_rate = detection.get("estimated_flow_rate")  # L/min or None

    # AI metadata (optional)
    ai = detection.get("ai") or {}
    detection_source = detection.get("detection_source", "RULE")

    existing = find_active_incident(db, sensor_obj.id, det_type)

    if existing:
        # update estimated loss conservatively: compute loss since detected_at and take max
        now = reading.timestamp or datetime.utcnow()
        minutes = max(0.0, (now - existing.detected_at).total_seconds() / 60.0)
        current_est = _estimate_loss_from_rate_lpm(est_rate, minutes)
        existing.estimated_loss_liters = max(existing.estimated_loss_liters or 0.0, current_est)
        existing.severity = max(existing.severity, severity)
        existing.priority_score = _calculate_priority(existing.severity, existing.estimated_loss_liters or 0.0)

        # update AI-related fields if provided
        try:
            if ai:
                existing.ai_anomaly_score = float(ai.get("anomaly_score")) if ai.get("anomaly_score") is not None else existing.ai_anomaly_score
                existing.ai_detected = bool(ai.get("is_anomaly")) if ai.get("is_anomaly") is not None else existing.ai_detected
                existing.ai_model = ai.get("model") or existing.ai_model
                existing.ai_reason = ai.get("reason") or existing.ai_reason
        except Exception:
            # protect against any AI parsing error
            pass

        # detection_source may be updated
        if detection_source:
            existing.detection_source = detection_source

        db.add(existing)
        db.commit()
        db.refresh(existing)
        return existing
    else:
        # create new incident
        now = reading.timestamp or datetime.utcnow()
        estimated_loss = 0.0
        # estimate loss from detection window: assume lost since detection for 1 minute minimum
        minutes = 1.0
        if est_rate is not None:
            estimated_loss = _estimate_loss_from_rate_lpm(est_rate, minutes)
        priority = _calculate_priority(severity, estimated_loss)

        # prepare AI fields
        ai_anomaly_score = None
        ai_detected = False
        ai_model = None
        ai_reason = None
        try:
            if ai:
                ai_anomaly_score = float(ai.get("anomaly_score")) if ai.get("anomaly_score") is not None else None
                ai_detected = bool(ai.get("is_anomaly")) if ai.get("is_anomaly") is not None else False
                ai_model = ai.get("model")
                ai_reason = ai.get("reason")
        except Exception:
            ai_anomaly_score = None
            ai_detected = False
            ai_model = None
            ai_reason = None

        inc = LeakIncident(
            sensor_id=sensor_obj.id,
            building_id=sensor_obj.building_id or 0,
            zone_id=sensor_obj.zone_id or 0,
            detected_at=now,
            detection_type=det_type,
            severity=severity,
            priority_score=priority,
            estimated_loss_liters=estimated_loss,
            status="active",
            ai_anomaly_score=ai_anomaly_score,
            ai_detected=ai_detected,
            ai_model=ai_model,
            ai_reason=ai_reason,
            detection_source=detection_source,
        )
        db.add(inc)
        db.commit()
        db.refresh(inc)
        return inc


def resolve_incident(db, incident_id: int):
    inc = db.query(LeakIncident).get(incident_id)
    if not inc:
        return None
    inc.status = "resolved"
    inc.resolved_at = datetime.utcnow()
    db.add(inc)
    db.commit()
    db.refresh(inc)
    return inc


def list_active_incidents(db):
    return db.query(LeakIncident).filter(LeakIncident.status == "active").all()


def get_incident(db, incident_id: int):
    return db.query(LeakIncident).get(incident_id)
