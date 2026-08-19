from app.database import SessionLocal
from app import models

db = SessionLocal()
try:
    b = db.query(models.Building).filter_by(name='live_b').first()
    if not b:
        b = models.Building(name='live_b')
        db.add(b); db.commit(); db.refresh(b)
    z = db.query(models.Zone).filter_by(name='live_z', building_id=b.id).first()
    if not z:
        z = models.Zone(name='live_z', building_id=b.id)
        db.add(z); db.commit(); db.refresh(z)
    print(b.id, z.id)
finally:
    db.close()
