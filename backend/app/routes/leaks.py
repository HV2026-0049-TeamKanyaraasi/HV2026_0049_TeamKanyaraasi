from fastapi import APIRouter, HTTPException
from datetime import datetime
from typing import List
from ..database import SessionLocal
from .. import models

router = APIRouter(prefix="/leaks", tags=["leaks"])


@router.get("/", summary="List leak incidents")
def list_leaks():
    db = SessionLocal()
    try:
        items = db.query(models.LeakIncident).order_by(models.LeakIncident.detected_at.desc()).all()
        return [
            {
                "id": i.id,
                "sensor_id": i.sensor_id,
                "building_id": i.building_id,
                "zone_id": i.zone_id,
                "detected_at": i.detected_at.isoformat() if i.detected_at else None,
                "detection_type": i.detection_type,
                "severity": i.severity,
                "priority_score": i.priority_score,
                "estimated_loss_liters": i.estimated_loss_liters,
                "status": i.status,
                "resolved_at": i.resolved_at.isoformat() if i.resolved_at else None,
                # AI/enrichment fields (optional)
                "ai_anomaly_score": i.ai_anomaly_score,
                "ai_detected": bool(i.ai_detected) if i.ai_detected is not None else None,
                "ai_model": i.ai_model,
                "ai_reason": i.ai_reason,
                "detection_source": i.detection_source,
                # user report fields
                "report_source": i.report_source,
                "photo_reference": i.photo_reference,
                "user_description": i.user_description,
                "cv_classification": i.cv_classification,
                "cv_confidence": i.cv_confidence,
            }
            for i in items
        ]
    finally:
        db.close()


@router.get("/active", summary="List active leak incidents")
def list_active_leaks():
    db = SessionLocal()
    try:
        items = db.query(models.LeakIncident).filter(models.LeakIncident.status == 'active').order_by(models.LeakIncident.detected_at.desc()).all()
        return [{
            "id": i.id,
            "detection_type": i.detection_type,
            "detected_at": i.detected_at.isoformat() if i.detected_at else None,
            "priority_score": i.priority_score,
            "ai_anomaly_score": i.ai_anomaly_score,
            "ai_detected": bool(i.ai_detected) if i.ai_detected is not None else None,
            "detection_source": i.detection_source,
            "report_source": i.report_source,
            "photo_reference": i.photo_reference,
            "user_description": i.user_description,
            "cv_classification": i.cv_classification,
            "cv_confidence": i.cv_confidence,
            "severity": i.severity,
        } for i in items]
    finally:
        db.close()


@router.get("/{incident_id}", summary="Get leak incident by id")
def get_leak(incident_id: int):
    db = SessionLocal()
    try:
        inc = db.query(models.LeakIncident).get(incident_id)
        if not inc:
            raise HTTPException(status_code=404, detail="Incident not found")
        return {
            "id": inc.id,
            "sensor_id": inc.sensor_id,
            "building_id": inc.building_id,
            "zone_id": inc.zone_id,
            "detected_at": inc.detected_at.isoformat() if inc.detected_at else None,
            "detection_type": inc.detection_type,
            "severity": inc.severity,
            "priority_score": inc.priority_score,
            "estimated_loss_liters": inc.estimated_loss_liters,
            "status": inc.status,
            "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
            # AI/enrichment fields
            "ai_anomaly_score": inc.ai_anomaly_score,
            "ai_detected": bool(inc.ai_detected) if inc.ai_detected is not None else None,
            "ai_model": inc.ai_model,
            "ai_reason": inc.ai_reason,
            "detection_source": inc.detection_source,
            "report_source": inc.report_source,
            "photo_reference": inc.photo_reference,
            "user_description": inc.user_description,
            "cv_classification": inc.cv_classification,
            "cv_confidence": inc.cv_confidence,
        }
    finally:
        db.close()


@router.patch("/{incident_id}/resolve", summary="Resolve an incident")
def resolve_incident(incident_id: int):
    db = SessionLocal()
    try:
        inc = db.query(models.LeakIncident).get(incident_id)
        if not inc:
            raise HTTPException(status_code=404, detail="Incident not found")
        inc.status = 'resolved'
        inc.resolved_at = datetime.utcnow()
        db.add(inc)
        db.commit()
        return {"id": inc.id, "status": inc.status, "resolved_at": inc.resolved_at.isoformat()}
    finally:
        db.close()
