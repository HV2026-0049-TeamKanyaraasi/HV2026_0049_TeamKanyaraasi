from fastapi import APIRouter, HTTPException, Request, status
from typing import Optional
from uuid import uuid4
import os
from ..database import SessionLocal
from .. import models
from ..ai.vision.classifier import classify_image

router = APIRouter(prefix="/leaks", tags=["leaks"])

# Local storage dir for uploaded photos
UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "/tmp/swg_uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


@router.post("/report", status_code=status.HTTP_201_CREATED)
async def report_leak(request: Request):
    """Accepts multipart/form-data or simple form posts. Using Request keeps route registration
    from requiring python-multipart to be installed (parsing will fail at runtime if missing).
    """
    # parse form at runtime; errors will be surfaced when endpoint is called
    try:
        form = await request.form()
    except Exception:
        # If multipart parser not available or parsing fails, surface a clear error
        raise HTTPException(status_code=400, detail="Unable to parse form data (multipart support required)")

    try:
        building_id = int(form.get("building_id"))
        zone_id = int(form.get("zone_id"))
        severity = int(form.get("severity"))
    except Exception:
        raise HTTPException(status_code=400, detail="Missing or invalid building_id, zone_id, or severity")

    leak_type = form.get("leak_type")
    description = form.get("description")

    # validate severity
    if severity < 1 or severity > 5:
        raise HTTPException(status_code=400, detail="Invalid severity; must be 1-5")

    # validate building/zone exist
    db = SessionLocal()
    try:
        b = db.query(models.Building).get(building_id)
        z = db.query(models.Zone).get(zone_id)
        if not b or not z:
            raise HTTPException(status_code=400, detail="Invalid building or zone")

        photo_ref = None
        cv_class = None
        cv_conf = None

        # User reports do not have an existing sensor reading, so we attach them to a
        # valid sensor record for the target building/zone to satisfy the FK constraint.
        sensor = db.query(models.Sensor).filter_by(building_id=building_id, zone_id=zone_id).order_by(models.Sensor.id.asc()).first()
        if not sensor:
            sensor = models.Sensor(
                sensor_id=f"user_report_{building_id}_{zone_id}_{uuid4().hex[:8]}",
                name=f"User report {building_id}/{zone_id}",
                building_id=building_id,
                zone_id=zone_id,
            )
            db.add(sensor)
            db.commit()
            db.refresh(sensor)

        # photo may be an UploadFile-like object if multipart parsing is available
        photo = form.get("photo")
        if photo:
            # photo could be Starlette UploadFile or raw bytes depending on parser
            content_type = getattr(photo, "content_type", None) or photo.content_type if hasattr(photo, "content_type") else None
            filename_attr = getattr(photo, "filename", None)
            try:
                # read bytes
                contents = await photo.read() if hasattr(photo, "read") else photo
            except Exception:
                contents = None

            if contents is None:
                raise HTTPException(status_code=400, detail="Unable to read uploaded file")

            if content_type not in ALLOWED_TYPES:
                raise HTTPException(status_code=400, detail="Unsupported image type")

            if len(contents) > MAX_FILE_SIZE:
                raise HTTPException(status_code=400, detail="File too large")

            ext = ALLOWED_TYPES.get(content_type, ".jpg")
            filename = f"{uuid4().hex}{ext}"
            safe_path = os.path.join(UPLOAD_DIR, filename)
            # write
            with open(safe_path, "wb") as f:
                f.write(contents)
            photo_ref = filename
            # classify
            try:
                res = classify_image(safe_path)
                cv_class = res.get("classification")
                cv_conf = res.get("confidence")
            except Exception:
                cv_class = "unknown"
                cv_conf = None

        # combine with provided leak_type
        detection_type = leak_type if leak_type else (cv_class if cv_class else "unknown")

        # create incident record (no sensor context from user report)
        inc = models.LeakIncident(
            sensor_id=sensor.id,
            building_id=building_id,
            zone_id=zone_id,
            detection_type=detection_type,
            severity=severity,
            priority_score=0.0,
            estimated_loss_liters=0.0,
            status="active",
            # mark as user-reported
            report_source="user",
            detection_source='USER-REPORTED',
            # AI fields left explicitly None to indicate AI was not executed for user reports
            ai_anomaly_score=None,
            ai_detected=None,
            ai_model=None,
            ai_reason=None,
            photo_reference=photo_ref,
            user_description=description,
            cv_classification=cv_class,
            cv_confidence=cv_conf,
        )
        db.add(inc)
        db.commit()
        db.refresh(inc)

        # compute priority via existing function - keep it simple here
        # priority uses severity and estimated loss; we will boost priority slightly if classifier indicates pipe_leak
        if cv_class == "pipe_leak":
            inc.priority_score = float(severity * 12.0)
        else:
            inc.priority_score = float(severity * 10.0)
        db.add(inc)
        db.commit()
        db.refresh(inc)

        return {
            "incident_id": inc.id,
            "report_source": inc.report_source,
            "classification": inc.cv_classification,
            "confidence": inc.cv_confidence,
            "priority": inc.priority_score,
            "status": inc.status,
        }
    finally:
        db.close()
