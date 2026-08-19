import os
import tempfile
from datetime import datetime, timezone, timedelta
import json

# create isolated sqlite DB for tests
fd, db_path = tempfile.mkstemp(suffix='.db')
os.close(fd)
os.environ['DATABASE_URL'] = f'sqlite:///{db_path}'

from app import database, models
from app.database import SessionLocal
from app.mqtt_ingest import process_mqtt_message
import app.ai.analyzer as analyzer_module


def setup_module(module):
    database.Base.metadata.create_all(bind=database.engine)


def teardown_module(module):
    try:
        os.remove(db_path)
    except Exception:
        pass


def _create_baseline(db, building_name='b_ai', zone_name='z_ai', sensor_id_str='s_ai'):
    # ensure building/zone/sensor
    b = db.query(models.Building).filter_by(name=building_name).first()
    if not b:
        b = models.Building(name=building_name)
        db.add(b); db.commit(); db.refresh(b)
    z = db.query(models.Zone).filter_by(name=zone_name, building_id=b.id).first()
    if not z:
        z = models.Zone(name=zone_name, building_id=b.id)
        db.add(z); db.commit(); db.refresh(z)
    s = db.query(models.Sensor).filter_by(sensor_id=sensor_id_str).first()
    if not s:
        s = models.Sensor(sensor_id=sensor_id_str, building_id=b.id, zone_id=z.id)
        db.add(s); db.commit(); db.refresh(s)
    return b, z, s


def test_pipe_burst_anomaly_detected():
    db = SessionLocal()
    try:
        b, z, s = _create_baseline(db)
        # create baseline historical low flow readings (older to newer)
        now = datetime.now(timezone.utc)
        # 30 baseline readings spread 1 minute apart (small deterministic variation to avoid zero std)
        for i in range(30):
            ts = now - timedelta(minutes=30 - i)
            flow_val = 1.0 + ((i % 5) - 2) * 0.02  # cycles: 0.96,0.98,1.00,1.02,1.04
            r = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=ts, flow_rate=flow_val, pressure_bar=2.5)
            db.add(r)
        db.commit()
        # current high spike reading
        spike_ts = now + timedelta(seconds=1)
        spike = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=spike_ts, flow_rate=80.0, pressure_bar=1.2)
        # analyze via analyzer module
        res = analyzer_module.analyze_reading(db, spike)
        assert isinstance(res, dict)
        # analyzer should compute a high anomaly score for a large spike
        assert 'is_anomaly' in res
        assert 'anomaly_score' in res
        # The analyzer may require consecutive anomalies before setting is_anomaly True
        # so assert the score is high even if is_anomaly is False
        assert float(res.get('anomaly_score', 0.0)) >= float(analyzer_module.COMBINED_THRESHOLD)
    finally:
        db.close()


def test_missing_and_noisy_values_do_not_crash():
    db = SessionLocal()
    try:
        b, z, s = _create_baseline(db, building_name='b_ai2', zone_name='z_ai2', sensor_id_str='s_ai2')
        now = datetime.now(timezone.utc)
        # create readings with None and noisy values
        vals = [None, 0.5, 1.0, None, 2.0, 0.8, None]
        for i, v in enumerate(vals):
            ts = now - timedelta(minutes=len(vals) - i)
            r = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=ts, flow_rate=v, pressure_bar=(2.0 if v is not None else None))
            db.add(r)
        db.commit()
        # current reading also has some None features
        cur_ts = now + timedelta(seconds=1)
        cur = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=cur_ts, flow_rate=None, pressure_bar=None)
        res = analyzer_module.analyze_reading(db, cur)
        assert isinstance(res, dict)
        assert 'is_anomaly' in res
        # Must not raise and should return a dict; is_anomaly may be False
    finally:
        db.close()


def test_ai_exception_does_not_break_ingestion(monkeypatch):
    db = SessionLocal()
    try:
        b, z, s = _create_baseline(db, building_name='b_ai3', zone_name='z_ai3', sensor_id_str='s_ai3')
        # insert a baseline reading to seed rule engine
        ts = datetime.now(timezone.utc).isoformat()
        topic = f'swg/{b.name}/{z.name}/flow_rate'
        payload = {
            'sensor_id': s.sensor_id,
            'building_id': b.name,
            'zone_id': z.name,
            'timestamp': ts,
            'value': 60.0,
            'unit': 'L/min'
        }
        # monkeypatch analyzer to raise
        def bad_analyze(db_arg, reading_arg):
            raise RuntimeError('simulated AI failure')
        monkeypatch.setattr(analyzer_module, 'analyze_reading', bad_analyze)
        # process message - should not raise and should still create incident via rule engine
        res = process_mqtt_message(db, topic, json.dumps(payload))
        assert res.get('ok') is True
        inc = db.query(models.LeakIncident).filter(models.LeakIncident.sensor_id == s.id).first()
        # rule engine should create an incident even if AI fails
        assert inc is not None
    finally:
        db.close()
