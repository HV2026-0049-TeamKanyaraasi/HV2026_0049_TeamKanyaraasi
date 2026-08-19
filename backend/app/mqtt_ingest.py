"""MQTT ingestion handler for SmartWater Guardian

Provides a message processor function `process_mqtt_message(session, topic, payload_str)`
which validates incoming messages and writes Sensor/Building/Zone/SensorReading records.

The module also provides a helper `start_mqtt_listener()` that can be used to run a live
MQTT client (not started automatically) — tests should call process_mqtt_message directly.
"""
from __future__ import annotations
import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.exc import IntegrityError

from .database import SessionLocal
from . import models

log = logging.getLogger("swg.mqtt")


class IncomingPayload(BaseModel):
    sensor_id: str
    building_id: str
    zone_id: str
    timestamp: str
    value: Optional[float]
    unit: Optional[str]

    @field_validator("timestamp", mode="before")
    def validate_timestamp(cls, v):
        # ensure ISO-8601 UTC parseable
        try:
            dt = datetime.fromisoformat(v)
        except Exception:
            raise ValueError("invalid timestamp format")
        # Normalize tz-aware to UTC naive with tzinfo
        if dt.tzinfo is None:
            # assume UTC if no tzinfo
            dt = dt.replace(tzinfo=datetime.now().astimezone().tzinfo)
        return dt.isoformat()


SENSOR_TYPE_TO_FIELD = {
    "flow_rate": "flow_rate",
    "tank_level": "tank_level",
    "pressure_bar": "pressure_bar",
    "temperature_c": "temperature_c",
}


def _ensure_building_zone_sensor(db, building_id: str, zone_id: str, sensor_id: str):
    # get or create building
    b = db.query(models.Building).filter_by(name=building_id).first()
    if not b:
        b = models.Building(name=building_id)
        db.add(b)
        db.commit()
        db.refresh(b)

    z = db.query(models.Zone).filter_by(name=zone_id, building_id=b.id).first()
    if not z:
        z = models.Zone(name=zone_id, building_id=b.id)
        db.add(z)
        db.commit()
        db.refresh(z)

    s = db.query(models.Sensor).filter_by(sensor_id=sensor_id).first()
    if not s:
        s = models.Sensor(sensor_id=sensor_id, building_id=b.id, zone_id=z.id)
        db.add(s)
        db.commit()
        db.refresh(s)

    return b, z, s


def process_mqtt_message(db, topic: str, payload_str: str) -> Dict[str, Any]:
    """Process one MQTT message payload string. Returns result dict for tests/logging.

    topic expected: swg/{building_id}/{zone_id}/{sensor_type}
    payload: JSON matching IncomingPayload
    """
    # parse topic
    parts = topic.split("/")
    if len(parts) != 4 or parts[0] != "swg":
        msg = f"invalid topic: {topic}"
        log.warning(msg)
        return {"ok": False, "error": msg}
    _, building_id, zone_id, sensor_type = parts
    if sensor_type not in SENSOR_TYPE_TO_FIELD:
        msg = f"unknown sensor_type: {sensor_type}"
        log.warning(msg)
        return {"ok": False, "error": msg}

    # parse payload JSON
    try:
        data = json.loads(payload_str)
    except Exception:
        msg = "malformed JSON"
        log.exception(msg)
        return {"ok": False, "error": msg}

    # Validate with pydantic
    try:
        incoming = IncomingPayload(**data)
    except ValidationError as e:
        log.warning("payload validation failed: %s", e)
        return {"ok": False, "error": "validation_failed", "details": e.errors()}

    # parse timestamp to datetime
    try:
        ts = datetime.fromisoformat(incoming.timestamp)
    except Exception:
        msg = "invalid timestamp"
        log.warning(msg)
        return {"ok": False, "error": msg}

    # Ensure building/zone/sensor exist
    try:
        b, z, s = _ensure_building_zone_sensor(db, incoming.building_id, incoming.zone_id, incoming.sensor_id)
    except Exception:
        log.exception("db create failure")
        return {"ok": False, "error": "db_create_failure"}

    # upsert reading: create a SensorReading row or update existing by unique constraint
    field = SENSOR_TYPE_TO_FIELD[sensor_type]
    reading = models.SensorReading(
        sensor_id=s.id,
        building_id=b.id,
        zone_id=z.id,
        timestamp=ts,
    )
    # set the appropriate field
    setattr(reading, field, incoming.value)

    try:
        db.add(reading)
        db.commit()
        db.refresh(reading)
        log.info("Inserted reading id=%s sensor=%s %s=%s", reading.id, s.sensor_id, field, incoming.value)
        # run detection asynchronously (best-effort) — errors must not break ingestion
        try:
            from .services.leak_detection import rule_engine, incident_service
            from .ai import analyze_reading as ai_analyze_reading
            detections = rule_engine.analyze_reading(db, reading)
            ai_result = None
            try:
                ai_result = ai_analyze_reading(db, reading)
            except Exception:
                log.exception("AI analysis failed on insert — continuing")
            if detections:
                for d in detections:
                    if ai_result:
                        d.setdefault("ai", ai_result)
                        d["detection_source"] = "RULE+AI" if ai_result.get("is_anomaly") else "RULE"
                    else:
                        d["detection_source"] = "RULE"
                    incident_service.create_or_update_incident(db, d, reading, s)
            else:
                # no rule detections; consider AI-only if enabled via env var
                allow_ai_only = os.environ.get("AI_ALLOW_AI_ONLY", "false").lower() == "true"
                if ai_result and ai_result.get("is_anomaly") and allow_ai_only:
                    d = {
                        "detected": True,
                        "detection_type": "ai_anomaly",
                        "severity": 3,
                        "reason": f"AI anomaly: {ai_result.get('reason')}",
                        "estimated_flow_rate": getattr(reading, "flow_rate", None),
                        "ai": ai_result,
                        "detection_source": "AI",
                    }
                    incident_service.create_or_update_incident(db, d, reading, s)
        except Exception:
            log.exception("Leak detection failed on insert — continuing")
        return {"ok": True, "id": reading.id}
    except IntegrityError:
        db.rollback()
        # duplicate reading for sensor+timestamp => update existing row to set the field
        existing = (
            db.query(models.SensorReading)
            .filter(models.SensorReading.sensor_id == s.id, models.SensorReading.timestamp == ts)
            .first()
        )
        if existing:
            setattr(existing, field, incoming.value)
            try:
                db.add(existing)
                db.commit()
                db.refresh(existing)
                log.info("Updated existing reading id=%s sensor=%s %s=%s", existing.id, s.sensor_id, field, incoming.value)
                # detection on update
                try:
                    from .services.leak_detection import rule_engine, incident_service
                    from .ai import analyze_reading as ai_analyze_reading
                    detections = rule_engine.analyze_reading(db, existing)
                    ai_result = None
                    try:
                        ai_result = ai_analyze_reading(db, existing)
                    except Exception:
                        log.exception("AI analysis failed on update — continuing")
                    if detections:
                        for d in detections:
                            if ai_result:
                                d.setdefault("ai", ai_result)
                                d["detection_source"] = "RULE+AI" if ai_result.get("is_anomaly") else "RULE"
                            else:
                                d["detection_source"] = "RULE"
                            incident_service.create_or_update_incident(db, d, existing, s)
                    else:
                        # no rule detections; consider AI-only if enabled via env var
                        allow_ai_only = os.environ.get("AI_ALLOW_AI_ONLY", "false").lower() == "true"
                        if ai_result and ai_result.get("is_anomaly") and allow_ai_only:
                            d = {
                                "detected": True,
                                "detection_type": "ai_anomaly",
                                "severity": 3,
                                "reason": f"AI anomaly: {ai_result.get('reason')}",
                                "estimated_flow_rate": getattr(existing, "flow_rate", None),
                                "ai": ai_result,
                                "detection_source": "AI",
                            }
                            incident_service.create_or_update_incident(db, d, existing, s)
                except Exception:
                    log.exception("Leak detection failed on update — continuing")
                return {"ok": True, "id": existing.id, "updated": True}
            except Exception:
                db.rollback()
                log.exception("Failed updating existing reading")
                return {"ok": False, "error": "update_failed"}
        else:
            log.exception("IntegrityError but no existing reading found")
            return {"ok": False, "error": "integrity_error"}
    except Exception:
        db.rollback()
        log.exception("Failed inserting reading")
        return {"ok": False, "error": "insert_failed"}


# Live MQTT listener helper (not auto-started)
try:
    import paho.mqtt.client as mqtt
except Exception:  # pragma: no cover - runtime dependency
    mqtt = None

class LiveMQTTListener:
    def __init__(self, app=None, broker: str = "localhost", port: int = 1883, client_id: Optional[str] = None, username: Optional[str] = None, password: Optional[str] = None, keepalive: int = 60):
        if mqtt is None:
            raise RuntimeError("paho-mqtt is required to run LiveMQTTListener")
        self.app = app
        # use newer callback API to avoid deprecation warnings in paho-mqtt
        try:
            self.client = mqtt.Client(client_id=client_id, callback_api_version=2)
        except TypeError:
            # older paho-mqtt may not support callback_api_version arg; fall back
            self.client = mqtt.Client(client_id=client_id)
        if username:
            try:
                self.client.username_pw_set(username, password)
            except Exception:
                log.exception("Failed setting MQTT username/password")
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect
        self.broker = broker
        self.port = port
        self.keepalive = keepalive
        self._connected = False
        self._stop_event = False

    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            log.info("[MQTT] Connected to %s:%s", self.broker, self.port)
            client.subscribe("swg/+/+/+")
            log.info("[MQTT] Subscribed to swg/+/+/+")
            self._connected = True
            if self.app is not None:
                try:
                    self.app.state.mqtt_available = True
                    self.app.state.mqtt_connected = True
                except Exception:
                    pass
        else:
            log.warning("[MQTT] Connection failed: rc=%s", rc)

    def on_disconnect(self, client, userdata, rc):
        log.warning("[MQTT] Disconnected from %s:%s rc=%s", self.broker, self.port, rc)
        self._connected = False
        if self.app is not None:
            try:
                self.app.state.mqtt_connected = False
            except Exception:
                pass

    def on_message(self, client, userdata, msg):
        payload_str = msg.payload.decode("utf-8")
        db = SessionLocal()
        try:
            res = process_mqtt_message(db, msg.topic, payload_str)
            if not res.get("ok"):
                log.warning("Message processing failed: %s", res)
        finally:
            db.close()

    def start(self):
        try:
            log.info("[MQTT] Starting listener to %s:%s", self.broker, self.port)
            self.client.connect(self.broker, self.port, keepalive=self.keepalive)
            self.client.loop_start()
            # background reconnect loop
            from threading import Thread
            def _reconnect():
                import time
                while not self._stop_event:
                    if not self._connected:
                        try:
                            log.debug("Attempting MQTT reconnect to %s:%s", self.broker, self.port)
                            self.client.reconnect()
                        except Exception:
                            log.debug("[MQTT] Connection failed: reconnect attempt failed to %s:%s", self.broker, self.port)
                    time.sleep(2)
            self._thread = Thread(target=_reconnect, daemon=True)
            self._thread.start()
            if self.app is not None:
                try:
                    self.app.state.mqtt_available = True
                except Exception:
                    pass
        except Exception as exc:
            log.exception("[MQTT] Connection failed: %s", exc)
            self._connected = False
            if self.app is not None:
                try:
                    self.app.state.mqtt_available = False
                    self.app.state.mqtt_connected = False
                except Exception:
                    pass

    def stop(self):
        try:
            self._stop_event = True
            try:
                self.client.loop_stop()
            except Exception:
                pass
            try:
                self.client.disconnect()
            except Exception:
                pass
            self._connected = False
            if self.app is not None:
                try:
                    self.app.state.mqtt_connected = False
                except Exception:
                    pass
        except Exception:
            log.exception("Error stopping MQTT client")
