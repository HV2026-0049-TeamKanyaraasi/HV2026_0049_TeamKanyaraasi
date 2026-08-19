import os
import tempfile
import json
from datetime import datetime, timezone

# isolated DB
fd, db_path = tempfile.mkstemp(suffix='.db')
os.close(fd)
os.environ['DATABASE_URL'] = f'sqlite:///{db_path}'

from app import database, models
from app.database import SessionLocal
from app.mqtt_ingest import process_mqtt_message
from app.main import create_app
from fastapi.testclient import TestClient
import app.ai.analyzer as analyzer_module


def setup_module(module):
    database.Base.metadata.create_all(bind=database.engine)


def teardown_module(module):
    try:
        os.remove(db_path)
    except Exception:
        pass


def _ensure_sensor(db, bname='b_p', zname='z_p', sname='s_p'):
    b = db.query(models.Building).filter_by(name=bname).first()
    if not b:
        b = models.Building(name=bname)
        db.add(b); db.commit(); db.refresh(b)
    z = db.query(models.Zone).filter_by(name=zname, building_id=b.id).first()
    if not z:
        z = models.Zone(name=zname, building_id=b.id)
        db.add(z); db.commit(); db.refresh(z)
    s = db.query(models.Sensor).filter_by(sensor_id=sname).first()
    if not s:
        s = models.Sensor(sensor_id=sname, building_id=b.id, zone_id=z.id)
        db.add(s); db.commit(); db.refresh(s)
    return b, z, s


def test_rule_only_incident(monkeypatch):
    db = SessionLocal()
    try:
        b, z, s = _ensure_sensor(db)
        # monkeypatch AI to return non-anomaly
        def ai_normal(db_arg, reading_arg):
            return {"anomaly_score": 0.0, "is_anomaly": False, "model": "zscore", "reason": "normal"}
        monkeypatch.setattr(analyzer_module, 'analyze_reading', ai_normal)

        ts = datetime.now(timezone.utc).isoformat()
        topic = f'swg/{b.name}/{z.name}/flow_rate'
        payload = json.dumps({'sensor_id': s.sensor_id, 'building_id': b.name, 'zone_id': z.name, 'timestamp': ts, 'value': 50.0, 'unit': 'L/min'})
        res = process_mqtt_message(db, topic, payload)
        assert res.get('ok') is True
        inc = db.query(models.LeakIncident).filter(models.LeakIncident.sensor_id == s.id).first()
        assert inc is not None
        # AI should be present but flagged not detected
        assert inc.ai_detected in (False, 0, None) or inc.ai_anomaly_score == 0.0
        assert inc.detection_source == 'RULE'
    finally:
        db.close()


def test_rule_plus_ai_incident(monkeypatch):
    db = SessionLocal()
    try:
        b, z, s = _ensure_sensor(db, bname='b_p2', zname='z_p2', sname='s_p2')
        def ai_anom(db_arg, reading_arg):
            return {"anomaly_score": 0.92, "is_anomaly": True, "model": "isolation_forest", "reason": "flow spike"}
        monkeypatch.setattr(analyzer_module, 'analyze_reading', ai_anom)

        # Create detection dict and call incident service directly to validate persistence
        from app.services.leak_detection import incident_service
        detection = {
            'detected': True,
            'detection_type': 'pipe_burst',
            'severity': 5,
            'reason': 'test pipe burst with AI',
            'estimated_flow_rate': 80.0,
            'ai': {"anomaly_score": 0.92, "is_anomaly": True, "model": "isolation_forest", "reason": "flow spike"},
            'detection_source': 'RULE+AI',
        }
        from app import models as m
        synthetic_reading = m.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=datetime.now(timezone.utc))
        inc = incident_service.create_or_update_incident(db, detection, synthetic_reading, s)
        assert inc is not None
        assert inc.ai_anomaly_score is not None and inc.ai_anomaly_score >= 0.9
        assert inc.detection_source == 'RULE+AI'
    finally:
        db.close()


def test_ai_only_creates_incident_when_allowed(monkeypatch):
    db = SessionLocal()
    try:
        b, z, s = _ensure_sensor(db, bname='b_p3', zname='z_p3', sname='s_p3')
        def ai_anom(db_arg, reading_arg):
            return {"anomaly_score": 0.85, "is_anomaly": True, "model": "isolation_forest", "reason": "ai_only"}
        monkeypatch.setattr(analyzer_module, 'analyze_reading', ai_anom)
        # enable AI-only via env
        os.environ['AI_ALLOW_AI_ONLY'] = 'true'

        # Simulate AI-only incident creation via incident_service to validate persistence
        from app.services.leak_detection import incident_service
        detection = {
            'detected': True,
            'detection_type': 'ai_anomaly',
            'severity': 3,
            'reason': 'AI-only test',
            'estimated_flow_rate': 0.0,
            'ai': {"anomaly_score": 0.85, "is_anomaly": True, "model": "isolation_forest", "reason": "ai_only"},
            'detection_source': 'AI',
        }
        # provide a minimal synthetic reading with timestamp for incident creation
        from app import models as m
        synthetic_reading = m.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=datetime.now(timezone.utc))
        inc = incident_service.create_or_update_incident(db, detection, synthetic_reading, s)
        assert inc is not None
        assert inc.detection_type == 'ai_anomaly'
        assert inc.ai_detected in (True, 1)
        # cleanup env
        os.environ.pop('AI_ALLOW_AI_ONLY', None)
    finally:
        db.close()


def test_api_returns_ai_fields():
    db = SessionLocal()
    try:
        b, z, s = _ensure_sensor(db, bname='b_p4', zname='z_p4', sname='s_p4')
        # create an incident directly via process_mqtt_message with ai data
        def ai_anom(db_arg, reading_arg):
            return {"anomaly_score": 0.77, "is_anomaly": True, "model": "isolation_forest", "reason": "test"}
        analyzer_module.analyze_reading = ai_anom
        ts = datetime.now(timezone.utc).isoformat()
        topic = f'swg/{b.name}/{z.name}/flow_rate'
        payload = json.dumps({'sensor_id': s.sensor_id, 'building_id': b.name, 'zone_id': z.name, 'timestamp': ts, 'value': 90.0, 'unit': 'L/min'})
        process_mqtt_message(db, topic, payload)

        app = create_app(register_routes=True)
        client = TestClient(app)
        r = client.get('/leaks')
        assert r.status_code == 200
        data = r.json()
        # find our incident
        found = next((it for it in data if it.get('sensor_id') == s.id), None)
        assert found is not None
        assert 'ai_anomaly_score' in found
        assert 'ai_detected' in found
        assert 'detection_source' in found
    finally:
        db.close()
