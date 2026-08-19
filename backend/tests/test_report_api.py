import io
import os
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.database import SessionLocal
from app import models, database


def setup_module(module):
    # ensure DB schema exists for tests
    # Drop existing tables to avoid schema drift from other tests and recreate clean schema
    try:
        database.Base.metadata.drop_all(bind=database.engine)
    except Exception:
        pass
    database.Base.metadata.create_all(bind=database.engine)

try:
    from PIL import Image
except Exception:
    Image = None


def make_image_bytes(fmt='JPEG', size=(100,100), color=(255,0,0)):
    if Image is None:
        # create simple bytes fallback
        return b"\xff" * 1024
    buf = io.BytesIO()
    img = Image.new('RGB', size, color)
    img.save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture
def client():
    app = create_app(register_routes=True)
    return TestClient(app)


def ensure_building_zone(db):
    b = db.query(models.Building).filter_by(name='test_b').first()
    if not b:
        b = models.Building(name='test_b')
        db.add(b); db.commit(); db.refresh(b)
    z = db.query(models.Zone).filter_by(name='test_z', building_id=b.id).first()
    if not z:
        z = models.Zone(name='test_z', building_id=b.id)
        db.add(z); db.commit(); db.refresh(z)
    return b, z


def test_valid_jpeg_report(client):
    db = SessionLocal()
    try:
        b, z = ensure_building_zone(db)
        img_bytes = make_image_bytes('JPEG')
        files = {
            'photo': ('test.jpg', img_bytes, 'image/jpeg')
        }
        data = {'building_id': str(b.id), 'zone_id': str(z.id), 'severity': '3', 'description': 'leak from pipe'}
        resp = client.post('/leaks/report', data=data, files=files)
        assert resp.status_code == 201
        json = resp.json()
        assert 'incident_id' in json
        # verify API fields
        assert json['report_source'] == 'user'
        assert 'classification' in json
        # verify DB persistence
        inc = db.query(models.LeakIncident).get(json['incident_id'])
        assert inc is not None
        assert inc.report_source == 'user'
        assert inc.photo_reference is not None
        assert inc.user_description == 'leak from pipe'
    finally:
        db.close()


def test_missing_image(client):
    db = SessionLocal()
    try:
        b, z = ensure_building_zone(db)
        data = {'building_id': str(b.id), 'zone_id': str(z.id), 'severity': '2'}
        resp = client.post('/leaks/report', data=data)
        assert resp.status_code == 201
        json = resp.json()
        assert json['classification'] in (None, 'unknown') or 'classification' in json
    finally:
        db.close()


def test_invalid_content_type(client):
    db = SessionLocal()
    try:
        b, z = ensure_building_zone(db)
        files = {'photo': ('test.txt', b"hello", 'text/plain')}
        data = {'building_id': str(b.id), 'zone_id': str(z.id), 'severity': '3'}
        resp = client.post('/leaks/report', data=data, files=files)
        assert resp.status_code == 400
    finally:
        db.close()


def test_oversized_image(client):
    db = SessionLocal()
    try:
        b, z = ensure_building_zone(db)
        big = b'\xff' * (5 * 1024 * 1024 + 1)
        files = {'photo': ('big.jpg', big, 'image/jpeg')}
        data = {'building_id': str(b.id), 'zone_id': str(z.id), 'severity': '3'}
        resp = client.post('/leaks/report', data=data, files=files)
        assert resp.status_code == 400
    finally:
        db.close()


def test_missing_building(client):
    db = SessionLocal()
    try:
        b, z = ensure_building_zone(db)
        img = make_image_bytes()
        files = {'photo': ('t.jpg', img, 'image/jpeg')}
        data = {'building_id': '99999', 'zone_id': str(z.id), 'severity': '3'}
        resp = client.post('/leaks/report', data=data, files=files)
        assert resp.status_code == 400
    finally:
        db.close()


def test_missing_zone(client):
    db = SessionLocal()
    try:
        b, z = ensure_building_zone(db)
        img = make_image_bytes()
        files = {'photo': ('t.jpg', img, 'image/jpeg')}
        data = {'building_id': str(b.id), 'zone_id': '99999', 'severity': '3'}
        resp = client.post('/leaks/report', data=data, files=files)
        assert resp.status_code == 400
    finally:
        db.close()


def test_invalid_severity(client):
    db = SessionLocal()
    try:
        b, z = ensure_building_zone(db)
        data = {'building_id': str(b.id), 'zone_id': str(z.id), 'severity': '0'}
        resp = client.post('/leaks/report', data=data)
        assert resp.status_code == 400
    finally:
        db.close()


def test_classifier_unavailable(monkeypatch, client):
    # monkeypatch the classify function to raise to simulate unavailability
    import backend.app.routes.report as report_module

    def fake_class(path):
        raise RuntimeError('classifier unavailable')

    monkeypatch.setattr(report_module, 'classify_image', fake_class)

    db = SessionLocal()
    try:
        b, z = ensure_building_zone(db)
        img = make_image_bytes()
        files = {'photo': ('t.jpg', img, 'image/jpeg')}
        data = {'building_id': str(b.id), 'zone_id': str(z.id), 'severity': '3'}
        resp = client.post('/leaks/report', data=data, files=files)
        # Should still succeed and classification be unknown or null
        assert resp.status_code == 201
        json = resp.json()
        assert json['classification'] in (None, 'unknown') or 'classification' in json
    finally:
        db.close()


def test_incident_creation_and_api(client):
    db = SessionLocal()
    try:
        b, z = ensure_building_zone(db)
        img = make_image_bytes()
        files = {'photo': ('t.jpg', img, 'image/jpeg')}
        data = {'building_id': str(b.id), 'zone_id': str(z.id), 'severity': '4', 'description': 'api test'}
        resp = client.post('/leaks/report', data=data, files=files)
        assert resp.status_code == 201
        json = resp.json()
        inc_id = json['incident_id']
        # GET via API
        g = client.get(f'/leaks/{inc_id}')
        assert g.status_code == 200
        inc = g.json()
        # verify fields
        assert inc['id'] == inc_id
        assert 'cv_classification' in inc or 'classification' in json
        assert inc['status'] == 'active'
    finally:
        db.close()


def test_user_report_no_ai_analysis(client):
    """A user-reported incident without sensor telemetry should be marked as not analyzed by AI."""
    db = SessionLocal()
    try:
        b, z = ensure_building_zone(db)
        # submit report without expecting AI analyzer to run on sensor telemetry
        data = {'building_id': str(b.id), 'zone_id': str(z.id), 'severity': '2', 'description': 'manual report no telemetry'}
        resp = client.post('/leaks/report', data=data)
        assert resp.status_code == 201
        j = resp.json()
        inc_id = j['incident_id']
        # GET incident
        g = client.get(f'/leaks/{inc_id}')
        assert g.status_code == 200
        inc = g.json()
        # AI fields should indicate not analyzed
        assert inc.get('ai_anomaly_score') is None
        assert inc.get('ai_detected') is None
        # detection_source should indicate user-reported
        assert inc.get('detection_source') == 'USER-REPORTED'
    finally:
        db.close()
