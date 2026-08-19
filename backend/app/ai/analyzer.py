"""Simple AI anomaly detector for SmartWater Guardian

Provides:
- AIAnalyzer: rolling baseline z-score + IsolationForest when available
- analyze_reading(db, reading): returns dict with anomaly_score, is_anomaly, model, reason

Design notes:
- Works without labeled data
- Trains on recent historical sensor readings (unsupervised)
- Tolerates missing features
- Fails gracefully when sklearn is not available (returns is_anomaly=False, model='none')
- Configurable thresholds via environment variables
"""
from __future__ import annotations
import os
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple, List

import math

log = logging.getLogger("swg.ai")

# Optional scikit-learn import
try:
    from sklearn.ensemble import IsolationForest
    import numpy as np
    SKLEARN_AVAILABLE = True
except Exception:  # pragma: no cover - optional
    IsolationForest = None
    np = None
    SKLEARN_AVAILABLE = False

# Configuration
ROLLING_WINDOW_MINUTES = int(os.environ.get("AI_ROLLING_WINDOW_MINUTES", "60"))
IFOREST_TRAIN_SIZE = int(os.environ.get("AI_IFOREST_TRAIN_SIZE", "500"))
Z_SCORE_THRESHOLD = float(os.environ.get("AI_Z_SCORE_THRESHOLD", "3.0"))
COMBINED_THRESHOLD = float(os.environ.get("AI_COMBINED_THRESHOLD", "0.6"))
CONSECUTIVE_REQUIRED = int(os.environ.get("AI_CONSECUTIVE_REQUIRED", "2"))

# Simple in-memory per-sensor model cache
_models: Dict[int, Tuple[Optional[IsolationForest], datetime]] = {}

from .. import models


class AIAnalyzer:
    def __init__(self):
        self.models = _models

    def _load_recent_readings(self, db, sensor_id: int, minutes: int) -> List[models.SensorReading]:
        cutoff = datetime.utcnow() - timedelta(minutes=minutes)
        rows = (
            db.query(models.SensorReading)
            .filter(models.SensorReading.sensor_id == sensor_id, models.SensorReading.timestamp >= cutoff)
            .order_by(models.SensorReading.timestamp.desc())
            .limit(IFOREST_TRAIN_SIZE)
            .all()
        )
        return list(reversed(rows))  # oldest first

    def _extract_features(self, rows: List[models.SensorReading]) -> Tuple[List[List[float]], List[datetime]]:
        X = []
        times = []
        prev_flow = None
        for r in rows:
            flow = float(r.flow_rate) if r.flow_rate is not None else math.nan
            pressure = float(r.pressure_bar) if r.pressure_bar is not None else math.nan
            tank = float(r.tank_level) if r.tank_level is not None else math.nan
            ts = r.timestamp or datetime.utcnow()
            hour = float(ts.hour)
            dow = float(ts.weekday())
            delta = math.nan
            if prev_flow is not None and not math.isnan(flow) and not math.isnan(prev_flow):
                delta = flow - prev_flow
            prev_flow = flow if not math.isnan(flow) else prev_flow
            X.append([flow, pressure, tank, hour, dow, delta])
            times.append(ts)
        return X, times

    def _compute_rolling_stats(self, X: List[List[float]]) -> Tuple[Optional[float], Optional[float]]:
        # compute rolling mean/std for flow only across X
        flows = [row[0] for row in X if not math.isnan(row[0])]
        if not flows:
            return None, None
        mean = float(sum(flows) / len(flows))
        var = float(sum((f - mean) ** 2 for f in flows) / len(flows))
        std = math.sqrt(var)
        return mean, std

    def _train_iforest(self, X: List[List[float]]):
        if not SKLEARN_AVAILABLE:
            return None
        # convert to numpy and impute simple NaNs with column means
        arr = np.array(X, dtype=float)
        # simple imputation: column means
        col_means = np.nanmean(arr, axis=0)
        inds = np.where(np.isnan(arr))
        arr[inds] = np.take(col_means, inds[1])
        if arr.shape[0] < 8:
            return None
        try:
            model = IsolationForest(n_estimators=100, contamination=0.01, random_state=42)
            model.fit(arr)
            return model
        except Exception:
            log.exception("Failed to train IsolationForest")
            return None

    def analyze_reading(self, db, reading: models.SensorReading) -> Dict[str, object]:
        """Analyze a single reading and return anomaly info.

        Returns: {anomaly_score: float(0..1), is_anomaly: bool, model: str, reason: str}
        """
        sensor_id = reading.sensor_id
        try:
            recent = self._load_recent_readings(db, sensor_id, ROLLING_WINDOW_MINUTES)
            # include the current reading as last element
            recent_rows = recent + [reading]
            X, times = self._extract_features(recent_rows)
            # compute rolling mean/std from historical (exclude last)
            hist_X = X[:-1] if len(X) > 1 else X
            mean, std = self._compute_rolling_stats(hist_X)
            flow_latest = X[-1][0]
            # Z-score
            z_score = None
            if mean is not None and std is not None and not math.isnan(flow_latest) and std > 0.0:
                z_score = abs((flow_latest - mean) / std)
            z_score_norm = 0.0
            if z_score is not None:
                # map to 0..1 for scores beyond threshold
                z_score_norm = min(1.0, z_score / (Z_SCORE_THRESHOLD * 2))

            # isolation forest score
            iforest_score = 0.0
            if SKLEARN_AVAILABLE:
                # get model or train
                model_entry = self.models.get(sensor_id)
                model = model_entry[0] if model_entry else None
                # train fresh model periodically or if missing
                need_train = model is None
                if model_entry:
                    # model_entry = (model, trained_at)
                    trained_at = model_entry[1]
                    if (datetime.utcnow() - trained_at).total_seconds() > 600:
                        need_train = True
                if need_train:
                    model = self._train_iforest(hist_X[-IFOREST_TRAIN_SIZE:])
                    if model is not None:
                        self.models[sensor_id] = (model, datetime.utcnow())
                if model is not None:
                    try:
                        arr = np.array([X[-1]], dtype=float)
                        # impute if necessary
                        col_means = np.nanmean(np.array(hist_X, dtype=float), axis=0)
                        inds = np.where(np.isnan(arr))
                        arr[inds] = np.take(col_means, inds[1])
                        score = float(model.decision_function(arr)[0])
                        # decision_function: larger -> more normal; invert and scale
                        iforest_score = min(1.0, max(0.0, (1.0 - (score + 1.0) / 2.0)))
                    except Exception:
                        log.exception("Iforest scoring failed")
                        iforest_score = 0.0
            # combine scores
            combined = (z_score_norm * 0.6) + (iforest_score * 0.4)
            is_anom = combined >= COMBINED_THRESHOLD
            # require consecutive anomalies check: inspect last few z-scores
            if CONSECUTIVE_REQUIRED > 1 and is_anom:
                consec = 1
                # scan backwards in hist_X
                for i in range(len(hist_X) - 1, max(-1, len(hist_X) - CONSECUTIVE_REQUIRED - 1), -1):
                    f = hist_X[i][0] if i >= 0 and len(hist_X) > 0 else math.nan
                    if mean is None or std is None or math.isnan(f) or std == 0:
                        break
                    z = abs((f - mean) / std)
                    if z >= Z_SCORE_THRESHOLD:
                        consec += 1
                    else:
                        break
                if consec < CONSECUTIVE_REQUIRED:
                    is_anom = False
            model_name = "isolation_forest" if SKLEARN_AVAILABLE else "zscore"
            reason_parts = []
            if z_score is not None:
                reason_parts.append(f"z={z_score:.2f}")
            if SKLEARN_AVAILABLE:
                reason_parts.append(f"if={iforest_score:.3f}")
            reason = ", ".join(reason_parts) or "insufficient_data"
            return {
                "anomaly_score": round(float(combined), 4),
                "is_anomaly": bool(is_anom),
                "model": model_name,
                "reason": reason,
                "z_score": (round(z_score, 3) if z_score is not None else None),
                "z_score_norm": round(z_score_norm, 3),
                "if_score": round(iforest_score, 4),
            }
        except Exception as e:
            log.exception("AI analysis failed")
            return {"anomaly_score": 0.0, "is_anomaly": False, "model": "none", "reason": str(e)}


# module-level singleton
_analyzer = AIAnalyzer()


def analyze_reading(db, reading):
    return _analyzer.analyze_reading(db, reading)
