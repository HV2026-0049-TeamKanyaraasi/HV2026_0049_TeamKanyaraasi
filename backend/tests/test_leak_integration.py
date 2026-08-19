import os
import tempfile
import json
from datetime import datetime, timezone

# test DB
fd, db_path = tempfile.mkstemp(suffix='.db')
os.close(fd)
os.environ['DATABASE_URL'] = f'sqlite:///{db_path}'

from app import database, models
from app.database import SessionLocal
from app.mqtt_ingest import process_mqtt_message


def setup_module(module):
    database.Base.metadata.create_all(bind=database.engine)


def teardown_module(module):
    try:
        os.remove(db_path)
    except Exception:
        pass


def test_integration_pipe_burst_creates_incident():
    db = SessionLocal()
    try:
        # create baseline low readings for sensor s_int (reuse if exists)
        b = db.query(models.Building).filter_by(name='bint').first()
        if not b:
            b = models.Building(name='bint')
            db.add(b)
            db.commit(); db.refresh(b)
        z = db.query(models.Zone).filter_by(name='zint', building_id=b.id).first()
        if not z:
            z = models.Zone(name='zint', building_id=b.id)
            db.add(z); db.commit(); db.refresh(z)
        s = db.query(models.Sensor).filter_by(sensor_id='sint').first()
        if not s:
            s = models.Sensor(sensor_id='sint', building_id=b.id, zone_id=z.id)
            db.add(s); db.commit(); db.refresh(s)

        # baseline
        ts = datetime.now(timezone.utc).isoformat()
        # send a high spike via process_mqtt_message
        topic = f'swg/{b.name}/{z.name}/flow_rate'
        payload = {
            'sensor_id': s.sensor_id,
            'building_id': b.name,
            'zone_id': z.name,
            'timestamp': ts,
            'value': 50.0,
            'unit': 'L/min'
        }
        res = process_mqtt_message(db, topic, json.dumps(payload))
        assert res.get('ok') is True
        # after processing, an incident should exist
        inc = db.query(models.LeakIncident).filter(models.LeakIncident.sensor_id == s.id).first()
        assert inc is not None
        assert inc.status == 'active'
        assert inc.detection_type in ('pipe_burst', 'high_sustained_flow')
    finally:
        db.close()
