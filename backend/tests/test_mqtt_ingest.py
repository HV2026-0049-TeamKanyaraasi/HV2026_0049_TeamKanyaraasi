import os
import tempfile
import importlib
from datetime import datetime, timezone
import json

# Use a temporary SQLite DB for tests
db_fd, db_path = tempfile.mkstemp(suffix='.db')
os.close(db_fd)
os.environ['DATABASE_URL'] = f'sqlite:///{db_path}'

# import app modules after setting DATABASE_URL
from app import database, models
from app.mqtt_ingest import process_mqtt_message
from app.database import SessionLocal


def setup_module(module):
    # ensure tables exist
    database.Base.metadata.create_all(bind=database.engine)


def teardown_module(module):
    try:
        os.remove(db_path)
    except Exception:
        pass


def test_valid_message():
    topic = 'swg/b1/z1/flow_rate'
    payload = {
        'sensor_id': 's1',
        'building_id': 'b1',
        'zone_id': 'z1',
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'value': 12.34,
        'unit': 'L/min'
    }
    db = SessionLocal()
    res = process_mqtt_message(db, topic, json.dumps(payload))
    db.close()
    assert res.get('ok') is True


def test_malformed_message():
    topic = 'swg/b1/z1/flow_rate'
    bad_payload = '{not json'
    db = SessionLocal()
    res = process_mqtt_message(db, topic, bad_payload)
    db.close()
    assert res.get('ok') is False
    assert res.get('error') == 'malformed JSON'


def test_missing_field():
    topic = 'swg/b1/z1/flow_rate'
    payload = {
        'sensor_id': 's2',
        'building_id': 'b1',
        # missing zone_id
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'value': 1.23,
        'unit': 'L/min'
    }
    db = SessionLocal()
    res = process_mqtt_message(db, topic, json.dumps(payload))
    db.close()
    assert res.get('ok') is False
    assert res.get('error') == 'validation_failed'


def test_duplicate_message():
    topic = 'swg/bdup/zdup/pressure_bar'
    ts = datetime.now(timezone.utc).isoformat()
    payload = {
        'sensor_id': 'sdup',
        'building_id': 'bdup',
        'zone_id': 'zdup',
        'timestamp': ts,
        'value': 2.5,
        'unit': 'bar'
    }
    db = SessionLocal()
    res1 = process_mqtt_message(db, topic, json.dumps(payload))
    res2 = process_mqtt_message(db, topic, json.dumps(payload))
    db.close()
    assert res1.get('ok') is True
    # second call should either update or be ok with updated True
    assert res2.get('ok') is True


def test_invalid_timestamp():
    topic = 'swg/b1/z1/flow_rate'
    payload = {
        'sensor_id': 's3',
        'building_id': 'b1',
        'zone_id': 'z1',
        'timestamp': 'not-a-timestamp',
        'value': 5.0,
        'unit': 'L/min'
    }
    db = SessionLocal()
    res = process_mqtt_message(db, topic, json.dumps(payload))
    db.close()
    assert res.get('ok') is False
    assert res.get('error') == 'validation_failed' or res.get('error') == 'invalid timestamp'
