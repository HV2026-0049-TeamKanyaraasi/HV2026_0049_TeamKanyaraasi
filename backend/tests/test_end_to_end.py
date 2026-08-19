import os
import tempfile
import json
from datetime import datetime, timezone

# Ensure test DB before importing app modules
db_fd, db_path = tempfile.mkstemp(suffix='.db')
os.close(db_fd)
os.environ['DATABASE_URL'] = f'sqlite:///{db_path}'

from app import database
from app.database import SessionLocal
from app import models
from app.main import create_app
from app.mqtt_ingest import process_mqtt_message
from fastapi.testclient import TestClient


def setup_module(module):
    database.Base.metadata.create_all(bind=database.engine)


def teardown_module(module):
    try:
        os.remove(db_path)
    except Exception:
        pass


def test_end_to_end_mqtt_to_api():
    db = SessionLocal()
    try:
        # create building/zone/sensor via helper (simulate producer side). Reuse if exists to avoid unique constraint issues.
        bname = 'e2e_b'
        zname = 'e2e_z'
        sname = 'e2e_s'
        b = db.query(models.Building).filter_by(name=bname).first()
        if not b:
            b = models.Building(name=bname)
            db.add(b)
            db.commit(); db.refresh(b)
        z = db.query(models.Zone).filter_by(name=zname, building_id=b.id).first()
        if not z:
            z = models.Zone(name=zname, building_id=b.id)
            db.add(z); db.commit(); db.refresh(z)
        s = db.query(models.Sensor).filter_by(sensor_id=sname).first()
        if not s:
            s = models.Sensor(sensor_id=sname, building_id=b.id, zone_id=z.id)
            db.add(s); db.commit(); db.refresh(s)

        # prepare app with routes registered
        app = create_app(register_routes=True)
        client = TestClient(app)

        # normal reading (low flow)
        ts = datetime.now(timezone.utc).isoformat()
        topic = f'swg/{b.name}/{z.name}/flow_rate'
        payload_normal = json.dumps({
            'sensor_id': s.sensor_id,
            'building_id': b.name,
            'zone_id': z.name,
            'timestamp': ts,
            'value': 0.5,
            'unit': 'L/min'
        })
        res = process_mqtt_message(db, topic, payload_normal)
        assert res.get('ok') is True

        # abnormal reading (big spike) that should trigger pipe_burst
        ts2 = datetime.now(timezone.utc).isoformat()
        payload_spike = json.dumps({
            'sensor_id': s.sensor_id,
            'building_id': b.name,
            'zone_id': z.name,
            'timestamp': ts2,
            'value': 100.0,
            'unit': 'L/min'
        })
        res2 = process_mqtt_message(db, topic, payload_spike)
        assert res2.get('ok') is True

        # query leaks API
        r = client.get('/leaks/active')
        assert r.status_code == 200
        data = r.json()
        # Expect at least one active incident
        assert isinstance(data, list)
        assert len(data) >= 1

        # fetch the created incident details via /leaks
        # list all incidents
        r_all = client.get('/leaks')
        assert r_all.status_code == 200
        all_inc = r_all.json()
        assert isinstance(all_inc, list)
        # find incident for our sensor
        found = None
        for inc in all_inc:
            if inc.get('sensor_id') == s.id:
                found = inc
                break
        assert found is not None, 'No incident found for sensor'
        # verify fields
        assert found['detection_type'] in ('pipe_burst', 'high_sustained_flow', 'night_time_flow')
        assert found['severity'] >= 1
        assert found['estimated_loss_liters'] is not None
        assert found['priority_score'] is not None
        assert found['status'] == 'active'

    finally:
        db.close()
