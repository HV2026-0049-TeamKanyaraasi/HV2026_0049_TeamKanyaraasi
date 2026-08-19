import os
import tempfile
import json
from datetime import datetime, timezone

# Ensure test DB
fd, path = tempfile.mkstemp(suffix='.db')
os.close(fd)
os.environ['DATABASE_URL'] = f'sqlite:///{path}'

from app import database, models
from app.database import SessionLocal
from app.mqtt_ingest import LiveMQTTListener


def setup_module(module):
    database.Base.metadata.create_all(bind=database.engine)


def teardown_module(module):
    try:
        os.remove(path)
    except Exception:
        pass


def test_listener_on_message_creates_incident():
    db = SessionLocal()
    try:
        # no need to pre-create building/zone/sensor; process_mqtt_message will create
        # craft payload
        b = 'mqttb'
        z = 'mqttz'
        s = 'mqttr'
        ts = datetime.now(timezone.utc).isoformat()
        topic = f'swg/{b}/{z}/flow_rate'
        payload_normal = json.dumps({
            'sensor_id': s,
            'building_id': b,
            'zone_id': z,
            'timestamp': ts,
            'value': 0.5,
            'unit': 'L/min'
        })
        # create listener instance but do not start network
        listener = LiveMQTTListener(app=None)
        # create fake message object
        class Msg:
            def __init__(self, topic, payload):
                self.topic = topic
                self.payload = payload
        msg = Msg(topic, payload_normal.encode('utf-8'))
        # call on_message to process
        listener.on_message(None, None, msg)

        # now send a spike via on_message
        payload_spike = json.dumps({
            'sensor_id': s,
            'building_id': b,
            'zone_id': z,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'value': 100.0,
            'unit': 'L/min'
        })
        msg2 = Msg(topic, payload_spike.encode('utf-8'))
        listener.on_message(None, None, msg2)

        # verify incident created
        inc = db.query(models.LeakIncident).filter(models.LeakIncident.detection_type != None).first()
        assert inc is not None
        assert inc.status == 'active'
    finally:
        db.close()
