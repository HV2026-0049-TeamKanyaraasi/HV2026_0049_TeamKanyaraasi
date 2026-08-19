#!/usr/bin/env python3
"""SmartWater Guardian sensor simulator

Simulates sensors and publishes MQTT messages to topics:
  swg/{building_id}/{zone_id}/{sensor_type}

Payload example:
{
  "sensor_id": "s-1",
  "building_id": "b-1",
  "zone_id": "z-1",
  "timestamp": "2026-01-01T00:00:00Z",
  "value": 12.34,
  "unit": "L/min"
}

Supports scenarios: normal, high_consumption, slow_leak, night_leak,
pipe_burst, tank_overflow, pressure_drop, sensor_failure

Features:
- realistic noise
- configurable interval
- CLI scenario selection
- reconnect to MQTT broker
- clean shutdown on SIGINT/SIGTERM
- deterministic demo mode (--demo)

Example:
  python simulator/sensor_simulator.py --scenario pipe_burst

"""
from __future__ import annotations
import argparse
import json
import logging
import math
import os
import random
import signal
import sys
import threading
import time
from datetime import datetime, timezone
from typing import Dict, Any

try:
    import paho.mqtt.client as mqtt
except Exception:  # pragma: no cover - runtime dependency
    mqtt = None

log = logging.getLogger("swg.simulator")
TANK_CAPACITY_LITERS = float(os.environ.get("TANK_CAPACITY_LITERS", "10000"))

STOP_EVENT = threading.Event()


def calculate_available_water_liters(capacity_liters: float = TANK_CAPACITY_LITERS, tank_level_percent: float = 80.0) -> float:
    """Return the liters available based on the current tank percentage."""
    percent = max(0.0, min(100.0, float(tank_level_percent)))
    return max(0.0, float(capacity_liters) * (percent / 100.0))


def estimate_water_loss_liters(flow_rate_lpm: float, duration_minutes: float) -> float:
    """Estimate water lost from flow over a given duration."""
    return max(0.0, float(flow_rate_lpm) * float(duration_minutes))


def update_tank_level_for_scenario(scenario: str, current_percent: float, elapsed_minutes: float = 1.0) -> float:
    """Apply a physically plausible tank trend for the active scenario."""
    current = max(0.0, min(100.0, float(current_percent)))
    scenario_key = (scenario or "normal").lower()
    deltas = {
        "normal": -0.12,
        "high_consumption": -0.28,
        "slow_leak": -0.42,
        "pipe_burst": -2.4,
        "tank_overflow": 0.2,
        "pressure_drop": -0.3,
        "night_leak": -0.5,
    }
    delta = deltas.get(scenario_key, -0.12)
    new_percent = current + (delta * elapsed_minutes)
    if scenario_key == "tank_overflow":
        new_percent = min(99.8, max(90.0, new_percent))
    if scenario_key == "pipe_burst":
        new_percent = max(15.0, new_percent)
    return max(0.0, min(100.0, new_percent))

SENSOR_TYPES = [
    ("flow_rate", "L/min"),
    ("tank_level", "%"),
    ("pressure_bar", "bar"),
    ("temperature_c", "C"),
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MQTTProducer:
    def __init__(self, host: str, port: int, client_id: str | None = None, keepalive: int = 60):
        if mqtt is None:
            raise RuntimeError("paho-mqtt is required for MQTT mode. Install with: pip install paho-mqtt")
        self.host = host
        self.port = port
        self.keepalive = keepalive
        self.client = mqtt.Client(client_id=client_id)
        # set simple callbacks
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self._connected = threading.Event()
        self._lock = threading.Lock()
        # optional: setup username/password from env in the future

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            log.info("MQTT connected to %s:%s", self.host, self.port)
            self._connected.set()
        else:
            log.warning("MQTT connect returned rc=%s", rc)

    def _on_disconnect(self, client, userdata, rc):
        log.warning("MQTT disconnected (rc=%s)", rc)
        self._connected.clear()
        # automatic reconnect handled by loop_start + reconnect attempts below

    def start(self):
        # Start loop and connect
        log.info("Starting MQTT client to %s:%s", self.host, self.port)
        try:
            self.client.connect(self.host, self.port, keepalive=self.keepalive)
        except Exception:
            log.exception("Initial MQTT connect failed")
        self.client.loop_start()
        # background thread will attempt periodic reconnects if disconnected
        threading.Thread(target=self._reconnect_loop, daemon=True).start()

    def _reconnect_loop(self):
        while not STOP_EVENT.is_set():
            if not self._connected.is_set():
                try:
                    log.debug("Attempting MQTT reconnect to %s:%s", self.host, self.port)
                    with self._lock:
                        self.client.reconnect()
                except Exception:
                    log.debug("Reconnect attempt failed")
            time.sleep(2)

    def publish(self, topic: str, payload: Dict[str, Any], qos: int = 0):
        if not self._connected.is_set():
            log.debug("MQTT not connected; skipping publish to %s", topic)
            return False
        try:
            payload_str = json.dumps(payload)
            self.client.publish(topic, payload_str, qos=qos)
            log.debug("Published to %s: %s", topic, payload_str)
            return True
        except Exception:
            log.exception("Failed to publish to MQTT topic %s", topic)
            return False

    def stop(self):
        try:
            self.client.loop_stop()
            self.client.disconnect()
        except Exception:
            log.exception("Error stopping MQTT client")


def apply_scenario(base: Dict[str, float], scenario: str, tick: int, cfg: Dict[str, Any]):
    """Modify base readings according to scenario and tick counter.
    Returns a dict of sensor_type -> value.
    """
    v = dict(base)  # copy
    # small ambient variations
    def noise(val, pct=0.02):
        return val * (1 + random.uniform(-pct, pct))

    # baseline noise
    for k in v:
        v[k] = noise(v[k], pct=0.02)

    if scenario == "normal":
        v["flow_rate"] = max(0.5, v["flow_rate"])
        v["tank_level"] = update_tank_level_for_scenario("normal", v["tank_level"], cfg.get("interval", 1.0) / 60.0)
    elif scenario == "high_consumption":
        if tick % max(1, int(5 / cfg["interval"])) == 0 or random.random() < 0.1:
            factor = random.uniform(1.5, 3.0)
            v["flow_rate"] *= factor
        v["tank_level"] = update_tank_level_for_scenario("high_consumption", v["tank_level"], cfg.get("interval", 1.0) / 60.0)
    elif scenario == "slow_leak":
        leak = random.uniform(0.05, 0.3)
        v["flow_rate"] += leak
        v["tank_level"] = update_tank_level_for_scenario("slow_leak", v["tank_level"], cfg.get("interval", 1.0) / 60.0)
    elif scenario == "night_leak":
        hour = datetime.utcnow().hour
        if 0 <= hour <= 6:
            leak = random.uniform(0.1, 0.6)
            v["flow_rate"] += leak
        v["tank_level"] = update_tank_level_for_scenario("night_leak", v["tank_level"], cfg.get("interval", 1.0) / 60.0)
    elif scenario == "pipe_burst":
        if random.random() < 0.02 or tick % max(1, int(30 / cfg["interval"])) == 0:
            burst = random.uniform(60.0, 150.0)
            v["flow_rate"] += burst
            v["pressure_bar"] *= 0.5
        v["tank_level"] = update_tank_level_for_scenario("pipe_burst", v["tank_level"], cfg.get("interval", 1.0) / 60.0)
    elif scenario == "tank_overflow":
        v["tank_level"] = update_tank_level_for_scenario("tank_overflow", v["tank_level"], cfg.get("interval", 1.0) / 60.0)
    elif scenario == "pressure_drop":
        if random.random() < 0.1:
            v["pressure_bar"] *= random.uniform(0.1, 0.6)
        v["tank_level"] = update_tank_level_for_scenario("pressure_drop", v["tank_level"], cfg.get("interval", 1.0) / 60.0)
    elif scenario == "sensor_failure":
        # simulate missing or bad readings
        # we'll mark some sensors with None value downstream
        if random.random() < 0.05:
            for k in v:
                if random.random() < 0.5:
                    v[k] = None
    else:
        pass

    # clamp and sensible ranges
    if v.get("flow_rate") is not None:
        v["flow_rate"] = max(0.0, min(v["flow_rate"], 10000.0))
    if v.get("tank_level") is not None:
        v["tank_level"] = max(-10.0, min(v["tank_level"], 110.0))
    if v.get("pressure_bar") is not None:
        v["pressure_bar"] = max(0.0, min(v["pressure_bar"], 50.0))
    if v.get("temperature_c") is not None:
        v["temperature_c"] = max(-50.0, min(v["temperature_c"], 150.0))

    return v


def create_base_readings(building_id: str, zone_id: str) -> Dict[str, float]:
    # Base realistic values could be adjusted per building/zone; keep simple defaults
    # flow_rate in L/min, tank_level in percent, pressure_bar in bar, temperature_c
    return {
        "flow_rate": random.uniform(0.5, 5.0),
        "tank_level": random.uniform(30.0, 90.0),
        "pressure_bar": random.uniform(1.5, 4.0),
        "temperature_c": random.uniform(10.0, 25.0),
    }


def publish_cycle(producer: MQTTProducer, cfg: Dict[str, Any]):
    building_id = cfg["building_id"]
    zone_id = cfg["zone_id"]
    sensor_id = cfg["sensor_id"]
    scenario = cfg["scenario"]
    interval = cfg["interval"]
    tick = 0
    base = create_base_readings(building_id, zone_id)

    while not STOP_EVENT.is_set():
        values = apply_scenario(base, scenario, tick, cfg)
        for sensor_type, unit in SENSOR_TYPES:
            val = values.get(sensor_type)
            topic = f"swg/{building_id}/{zone_id}/{sensor_type}"
            payload = {
                "sensor_id": sensor_id,
                "building_id": building_id,
                "zone_id": zone_id,
                "timestamp": utc_now_iso(),
                "value": val,
                "unit": unit,
            }
            # If sensor failure yields None, we publish a special message or skip
            if val is None:
                # publish a 'sensor_failure' diagnostic message instead
                payload["value"] = None
                payload["note"] = "sensor_failure"
                producer.publish(topic, payload)
            else:
                producer.publish(topic, payload)

        tick += 1
        time.sleep(interval)


def run(args: argparse.Namespace):
    if mqtt is None:
        print("paho-mqtt not installed. Install it with: pip install paho-mqtt")
        sys.exit(1)

    if args.demo:
        # deterministic demo seed
        random.seed(42)

    log.setLevel(logging.DEBUG if args.verbose else logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)

    producer = MQTTProducer(args.broker, args.port, client_id=args.client_id)
    producer.start()

    cfg = {
        "building_id": args.building_id,
        "zone_id": args.zone_id,
        "sensor_id": args.sensor_id,
        "scenario": args.scenario,
        "interval": args.interval,
    }

    # handle signals for clean shutdown
    def _handler(signum, frame):
        log.info("Received shutdown signal")
        STOP_EVENT.set()

    signal.signal(signal.SIGINT, _handler)
    signal.signal(signal.SIGTERM, _handler)

    try:
        publish_cycle(producer, cfg)
    except KeyboardInterrupt:
        STOP_EVENT.set()
    finally:
        log.info("Shutting down simulator")
        producer.stop()


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="SmartWater Guardian sensor simulator (MQTT publisher)")
    p.add_argument("--building-id", type=str, default="b-1")
    p.add_argument("--zone-id", type=str, default="z-1")
    p.add_argument("--sensor-id", type=str, default="s-1")
    p.add_argument("--broker", type=str, default="localhost")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--interval", type=float, default=2.0, help="Publish interval in seconds")
    p.add_argument("--scenario", type=str, default="normal", choices=[
        "normal",
        "high_consumption",
        "slow_leak",
        "night_leak",
        "pipe_burst",
        "tank_overflow",
        "pressure_drop",
        "sensor_failure",
    ])
    p.add_argument("--demo", action="store_true", help="Deterministic demo mode (fixed RNG seed)")
    p.add_argument("--client-id", type=str, default=None)
    p.add_argument("--verbose", action="store_true")
    return p


if __name__ == "__main__":
    parser = build_arg_parser()
    args = parser.parse_args()
    run(args)
