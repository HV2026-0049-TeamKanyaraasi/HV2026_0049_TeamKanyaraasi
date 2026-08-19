from fastapi import APIRouter, HTTPException

from .. import models
from ..database import SessionLocal

router = APIRouter(tags=["locations"])


@router.get("/buildings", summary="List all buildings")
def list_buildings():
    db = SessionLocal()
    try:
        items = db.query(models.Building).order_by(models.Building.id.asc()).all()
        return [{"id": item.id, "name": item.name} for item in items]
    finally:
        db.close()


@router.get("/buildings/{building_id}/zones", summary="List zones for a building")
def list_zones_for_building(building_id: int):
    db = SessionLocal()
    try:
        building = db.query(models.Building).get(building_id)
        if not building:
            raise HTTPException(status_code=404, detail="Building not found")

        items = (
            db.query(models.Zone)
            .filter(models.Zone.building_id == building_id)
            .order_by(models.Zone.id.asc())
            .all()
        )
        return [{"id": item.id, "name": item.name, "building_id": item.building_id} for item in items]
    finally:
        db.close()
