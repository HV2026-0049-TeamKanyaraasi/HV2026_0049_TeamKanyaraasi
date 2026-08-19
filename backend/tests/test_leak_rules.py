import os
import tempfile
from datetime import datetime, timedelta, timezone

# Ensure test DB
db_fd, db_path = tempfile.mkstemp(suffix='.db')
os.close(db_fd)
os.environ['DATABASE_URL'] = f'sqlite:///{db_path}'

from app import database, models
from app.database import SessionLocal
from app.services.leak_detection import rule_engine


def setup_module(module):
    database.Base.metadata.create_all(bind=database.engine)


def teardown_module(module):
    try:
        os.remove(db_path)
    except Exception:
        pass


def _create_sensor(db, suffix: str = ""):
    # reuse if exists to avoid unique constraint issues across tests
    name_b = f"btest{suffix}"
    name_z = f"ztest{suffix}"
    name_s = f"stest{suffix}"
    b = db.query(models.Building).filter_by(name=name_b).first()
    if not b:
        b = models.Building(name=name_b)
        db.add(b)
        db.commit()
        db.refresh(b)
    z = db.query(models.Zone).filter_by(name=name_z, building_id=b.id).first()
    if not z:
        z = models.Zone(name=name_z, building_id=b.id)
        db.add(z)
        db.commit()
        db.refresh(z)
    s = db.query(models.Sensor).filter_by(sensor_id=name_s).first()
    if not s:
        s = models.Sensor(sensor_id=name_s, building_id=b.id, zone_id=z.id)
        db.add(s)
        db.commit()
        db.refresh(s)
    return b, z, s


def test_high_sustained_flow_detected():
    db = SessionLocal()
    try:
        b, z, s = _create_sensor(db, suffix="_hsf")
        now = datetime.now(timezone.utc)
        # insert readings over 30 minutes with high flow
        for i in range(30):
            ts = now - timedelta(minutes=30 - i)
            r = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=ts, flow_rate=15.0)
            db.add(r)
        db.commit()
        # latest reading
        latest = db.query(models.SensorReading).order_by(models.SensorReading.timestamp.desc()).first()
        res = rule_engine.analyze_reading(db, latest)
        types = [r['detection_type'] for r in res]
        assert 'high_sustained_flow' in types
    finally:
        db.close()


def test_pipe_burst_detected():
    db = SessionLocal()
    try:
        b, z, s = _create_sensor(db, suffix="_pb")
        now = datetime.now(timezone.utc)
        # baseline low
        for i in range(30):
            ts = now - timedelta(minutes=30 - i)
            r = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=ts, flow_rate=2.0)
            db.add(r)
        # current reading spike
        spike_ts = now
        spike = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=spike_ts, flow_rate=10.0)
        db.add(spike)
        db.commit()
        latest = spike
        res = rule_engine.analyze_reading(db, latest)
        types = [r['detection_type'] for r in res]
        assert 'pipe_burst' in types
    finally:
        db.close()


def test_night_time_flow_detected():
    db = SessionLocal()
    try:
        b, z, s = _create_sensor(db, suffix="_ntf")
        # craft a night timestamp (00:30)
        night_ts = datetime(2026, 1, 1, 0, 30, tzinfo=timezone.utc)
        # recent readings with flow
        for i in range(6):
            ts = night_ts - timedelta(minutes=10 * (6 - i))
            r = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=ts, flow_rate=2.0)
            db.add(r)
        current = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=night_ts, flow_rate=2.0)
        db.add(current)
        db.commit()
        res = rule_engine.analyze_reading(db, current)
        types = [r['detection_type'] for r in res]
        assert 'night_time_flow' in types
    finally:
        db.close()


def test_tank_overflow_detected():
    db = SessionLocal()
    try:
        b, z, s = _create_sensor(db, suffix="_tof")
        now = datetime.now(timezone.utc)
        r = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=now, tank_level=99.0)
        db.add(r)
        db.commit()
        latest = r
        res = rule_engine.analyze_reading(db, latest)
        types = [r['detection_type'] for r in res]
        assert 'tank_overflow' in types
    finally:
        db.close()


def test_pressure_drop_detected():
    db = SessionLocal()
    try:
        b, z, s = _create_sensor(db, suffix="_pd")
        now = datetime.now(timezone.utc)
        # insert pressure high then low within window
        r1 = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=now - timedelta(minutes=4), pressure_bar=3.0)
        r2 = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=now, pressure_bar=1.5)
        db.add(r1)
        db.add(r2)
        db.commit()
        res = rule_engine.analyze_reading(db, r2)
        types = [r['detection_type'] for r in res]
        assert 'pressure_drop' in types
    finally:
        db.close()


def test_stuck_sensor_detected():
    db = SessionLocal()
    try:
        b, z, s = _create_sensor(db, suffix="_stuck")
        now = datetime.now(timezone.utc)
        # repeated identical values
        for i in range(6):
            ts = now - timedelta(minutes=6 - i)
            r = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=ts, flow_rate=5.0)
            db.add(r)
        db.commit()
        latest = db.query(models.SensorReading).filter(models.SensorReading.sensor_id == s.id).order_by(models.SensorReading.timestamp.desc()).first()
        res = rule_engine.analyze_reading(db, latest)
        types = [r['detection_type'] for r in res]
        assert 'sensor_stuck_value' in types
    finally:
        db.close()


def test_pump_running_zero_flow_detected():
    db = SessionLocal()
    try:
        b, z, s = _create_sensor(db, suffix="_pz")
        now = datetime.now(timezone.utc)
        # baseline high
        for i in range(6):
            ts = now - timedelta(minutes=60 - 10 * i)
            r = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=ts, flow_rate=3.0)
            db.add(r)
        # current zero
        cur = models.SensorReading(sensor_id=s.id, building_id=b.id, zone_id=z.id, timestamp=now, flow_rate=0.0)
        db.add(cur)
        db.commit()
        res = rule_engine.analyze_reading(db, cur)
        types = [r['detection_type'] for r in res]
        assert 'pump_running_zero_flow' in types
    finally:
        db.close()
