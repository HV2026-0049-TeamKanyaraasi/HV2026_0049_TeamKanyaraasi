"""Deterministic rule engine for leak detection.

Provides analyze_reading(db, reading) which returns list of detection dicts.
Thresholds are configurable via environment variables.
"""
from datetime import datetime, timedelta
import os
from typing import List, Dict, Optional

from ...models import SensorReading, Sensor
from .baseline import get_recent_readings, compute_baseline_flow

# Configuration (centralized)
CONFIG = {
    "HIGH_SUSTAINED_FLOW_LPM": float(os.environ.get("SWG_HIGH_SUSTAINED_FLOW_LPM", "10.0")),
    "SUSTAINED_WINDOW_MINUTES": int(os.environ.get("SWG_SUSTAINED_WINDOW_MINUTES", "30")),
    "PIPE_BURST_MULTIPLIER": float(os.environ.get("SWG_PIPE_BURST_MULTIPLIER", "3.0")),
    "NIGHT_START": int(os.environ.get("SWG_NIGHT_START", "23")),
    "NIGHT_END": int(os.environ.get("SWG_NIGHT_END", "5")),
    "NIGHT_FLOW_THRESHOLD_LPM": float(os.environ.get("SWG_NIGHT_FLOW_THRESHOLD_LPM", "1.0")),
    "TANK_OVERFLOW_LEVEL": float(os.environ.get("SWG_TANK_OVERFLOW_LEVEL", "95.0")),  # percent
    "PRESSURE_DROP_BAR": float(os.environ.get("SWG_PRESSURE_DROP_BAR", "0.5")),
    "PRESSURE_DROP_WINDOW_MINUTES": int(os.environ.get("SWG_PRESSURE_DROP_WINDOW_MINUTES", "5")),
    "STUCK_VALUE_WINDOW_MINUTES": int(os.environ.get("SWG_STUCK_VALUE_WINDOW_MINUTES", "15")),
    "STUCK_VALUE_REPEAT": int(os.environ.get("SWG_STUCK_VALUE_REPEAT", "5")),
    "ZERO_FLOW_BASELINE_MIN_LPM": float(os.environ.get("SWG_ZERO_FLOW_BASELINE_MIN_LPM", "2.0")),
}


def _is_night(dt: datetime) -> bool:
    h = dt.hour
    start = CONFIG["NIGHT_START"]
    end = CONFIG["NIGHT_END"]
    if start < end:
        return start <= h < end
    else:
        # wraps midnight
        return h >= start or h < end


def _recent_values(readings: List[SensorReading], field: str) -> List[float]:
    vals = []
    for r in readings:
        v = getattr(r, field, None)
        if v is not None:
            vals.append(v)
    return vals


def detect_high_sustained_flow(db, sensor_obj: Sensor, reading: SensorReading) -> Optional[Dict]:
    window = CONFIG["SUSTAINED_WINDOW_MINUTES"]
    recent = get_recent_readings(db, sensor_obj.id, minutes=window, end_time=reading.timestamp)
    vals = _recent_values(recent, "flow_rate")
    if not vals:
        return None
    avg = sum(vals) / len(vals)
    threshold = CONFIG["HIGH_SUSTAINED_FLOW_LPM"]
    if avg >= threshold:
        return {
            "detected": True,
            "detection_type": "high_sustained_flow",
            "severity": 3,
            "reason": f"average flow {avg:.2f} L/min over last {window} min >= {threshold}",
            "estimated_flow_rate": avg,
        }
    return None


def detect_pipe_burst(db, sensor_obj: Sensor, reading: SensorReading) -> Optional[Dict]:
    # Compare current reading to baseline
    baseline_window = CONFIG["SUSTAINED_WINDOW_MINUTES"]
    recent = get_recent_readings(db, sensor_obj.id, minutes=baseline_window, end_time=reading.timestamp)
    baseline = compute_baseline_flow(recent)
    current = reading.flow_rate
    if current is None:
        return None
    multiplier = CONFIG["PIPE_BURST_MULTIPLIER"]
    if baseline > 0 and current >= baseline * multiplier and current >= CONFIG["HIGH_SUSTAINED_FLOW_LPM"]:
        return {
            "detected": True,
            "detection_type": "pipe_burst",
            "severity": 5,
            "reason": f"current flow {current:.2f} L/min >= {multiplier}x baseline {baseline:.2f}",
            "estimated_flow_rate": current,
        }
    return None


def detect_night_time_flow(db, sensor_obj: Sensor, reading: SensorReading) -> Optional[Dict]:
    ts = reading.timestamp
    if _is_night(ts):
        # get recent average
        recent = get_recent_readings(db, sensor_obj.id, minutes=60, end_time=reading.timestamp)
        avg = 0.0
        vals = _recent_values(recent, "flow_rate")
        if vals:
            avg = sum(vals) / len(vals)
        if avg >= CONFIG["NIGHT_FLOW_THRESHOLD_LPM"]:
            return {
                "detected": True,
                "detection_type": "night_time_flow",
                "severity": 2,
                "reason": f"night-time average flow {avg:.2f} L/min >= {CONFIG['NIGHT_FLOW_THRESHOLD_LPM']}",
                "estimated_flow_rate": avg,
            }
    return None


def detect_tank_overflow(db, sensor_obj: Sensor, reading: SensorReading) -> Optional[Dict]:
    lvl = reading.tank_level
    if lvl is None:
        return None
    try:
        pct = float(lvl)
    except Exception:
        return None
    if pct >= CONFIG["TANK_OVERFLOW_LEVEL"]:
        return {
            "detected": True,
            "detection_type": "tank_overflow",
            "severity": 4,
            "reason": f"tank level {pct:.1f}% >= overflow threshold {CONFIG['TANK_OVERFLOW_LEVEL']}%",
            "estimated_flow_rate": None,
        }
    return None


def detect_pressure_drop(db, sensor_obj: Sensor, reading: SensorReading) -> Optional[Dict]:
    window = CONFIG["PRESSURE_DROP_WINDOW_MINUTES"]
    recent = get_recent_readings(db, sensor_obj.id, minutes=window, end_time=reading.timestamp)
    vals = _recent_values(recent, "pressure_bar")
    if len(vals) < 2:
        return None
    # compute drop from max to min in window
    mx = max(vals)
    mn = min(vals)
    if (mx - mn) >= CONFIG["PRESSURE_DROP_BAR"]:
        return {
            "detected": True,
            "detection_type": "pressure_drop",
            "severity": 4,
            "reason": f"pressure dropped from {mx:.2f} to {mn:.2f} bar within {window} min",
            "estimated_flow_rate": None,
        }
    return None


def detect_pump_running_zero_flow(db, sensor_obj: Sensor, reading: SensorReading) -> Optional[Dict]:
    # If baseline indicates normal flow but current is zero, suspect anomaly
    current = reading.flow_rate
    if current is None:
        return None
    if current > 0:
        return None
    # baseline over longer window
    recent = get_recent_readings(db, sensor_obj.id, minutes=60, end_time=reading.timestamp)
    baseline = compute_baseline_flow(recent)
    if baseline >= CONFIG["ZERO_FLOW_BASELINE_MIN_LPM"]:
        return {
            "detected": True,
            "detection_type": "pump_running_zero_flow",
            "severity": 3,
            "reason": f"baseline flow {baseline:.2f} L/min >= {CONFIG['ZERO_FLOW_BASELINE_MIN_LPM']} but current flow is {current}",
            "estimated_flow_rate": 0.0,
        }
    return None


def detect_stuck_sensor(db, sensor_obj: Sensor, reading: SensorReading) -> Optional[Dict]:
    # If the same value repeats many times within a window for a field that should vary
    window = CONFIG["STUCK_VALUE_WINDOW_MINUTES"]
    recent = get_recent_readings(db, sensor_obj.id, minutes=window, end_time=reading.timestamp)
    vals = _recent_values(recent, "flow_rate")
    if not vals:
        return None
    last = vals[-1]
    repeats = sum(1 for v in vals if v == last)
    if repeats >= CONFIG["STUCK_VALUE_REPEAT"]:
        return {
            "detected": True,
            "detection_type": "sensor_stuck_value",
            "severity": 2,
            "reason": f"flow_rate value {last} repeated {repeats} times in last {window} minutes",
            "estimated_flow_rate": last,
        }
    return None


def analyze_reading(db, reading: SensorReading) -> List[Dict]:
    """Run all rules for a given reading. Returns list of detection dicts."""
    results: List[Dict] = []
    sensor_obj = db.query(Sensor).filter(Sensor.id == reading.sensor_id).first()
    if not sensor_obj:
        return results

    # individual rule calls
    for detector in [
        detect_pipe_burst,
        detect_high_sustained_flow,
        detect_night_time_flow,
        detect_tank_overflow,
        detect_pressure_drop,
        detect_pump_running_zero_flow,
        detect_stuck_sensor,
    ]:
        try:
            res = detector(db, sensor_obj, reading)
            if res and res.get("detected"):
                results.append(res)
        except Exception as e:
            # detectors must not raise to avoid breaking ingestion
            # log and continue
            import logging

            logging.getLogger("swg.leak.rules").exception("Detector %s failed: %s", detector.__name__, e)

    return results
