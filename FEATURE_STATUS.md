# SmartWater Guardian Feature Status

Source of truth: the repository code under `backend/`, `frontend/`, `simulator/`, `mqtt/`, and `scripts/`, plus the live validation commands run during this audit.

Validation snapshot:
- `python -m pytest -q`: 34 passed, 4 failed (`backend/tests/test_report_api.py`), all failures are in the leak report API path.
- `npm run build`: succeeded in `frontend/`.

## Feature status summary

- Virtual sensor simulation — IMPLEMENTED
- MQTT/Mosquitto — IMPLEMENTED
- LiveMQTTListener — IMPLEMENTED
- PostgreSQL — IMPLEMENTED
- SQLAlchemy — IMPLEMENTED
- Rule-based leak detection — IMPLEMENTED
- Z-score anomaly detection — IMPLEMENTED
- Isolation Forest — IMPLEMENTED
- AI persistence — IMPLEMENTED
- User leak reporting — IMPLEMENTED
- Image upload — IMPLEMENTED
- Image classification — PARTIALLY IMPLEMENTED
- Main water storage — IMPLEMENTED
- Water loss calculation — IMPLEMENTED
- React dashboard — IMPLEMENTED
- One-command startup — IMPLEMENTED
- Zone Risk Heatmap — NOT IMPLEMENTED
- Leak localization — NOT IMPLEMENTED
- Predictive leak risk — NOT IMPLEMENTED
- Water demand forecasting — NOT IMPLEMENTED
- Conservation recommendations — NOT IMPLEMENTED
- Conservation score — NOT IMPLEMENTED
- Maintenance workflow — PARTIALLY IMPLEMENTED
- Notifications — NOT IMPLEMENTED
- CNN/MobileNetV3 — NOT IMPLEMENTED
- Alembic migrations — NOT IMPLEMENTED
- Redis/Celery — NOT IMPLEMENTED
- Kubernetes — NOT IMPLEMENTED
- LoRaWAN — NOT IMPLEMENTED

## Implemented features

### Virtual sensor simulation
- Files/modules:
  - `simulator/sensor_simulator.py`
  - `scripts/start_demo.ps1`
- API/endpoint: none; the simulator publishes MQTT messages to topics like `swg/{building_id}/{zone_id}/{sensor_type}`.
- Tests:
  - `backend/tests/test_storage_model.py`
  - `backend/tests/test_end_to_end.py`

### MQTT/Mosquitto
- Files/modules:
  - `docker-compose.yml`
  - `mqtt/mosquitto.conf`
  - `backend/app/mqtt_ingest.py`
  - `backend/app/main.py`
- API/endpoint:
  - `GET /health` reports `mqtt` connectivity status via `app.state.mqtt_connected`.
- Tests:
  - `backend/tests/test_mqtt_ingest.py`
  - `backend/tests/test_mqtt_listener.py`
  - `backend/tests/test_health.py`

### LiveMQTTListener
- Files/modules:
  - `backend/app/mqtt_ingest.py` (`LiveMQTTListener` class)
  - `backend/app/main.py` (`create_app(..., register_routes=True)` starts the listener in the FastAPI lifespan)
- API/endpoint: none; listener is an internal background subscriber created at app startup.
- Tests:
  - `backend/tests/test_mqtt_listener.py`

### PostgreSQL
- Files/modules:
  - `docker-compose.yml`
  - `backend/app/database.py`
  - `backend/app/models.py`
  - `backend/requirements.txt`
- API/endpoint: none; backend uses `DATABASE_URL` to connect to Postgres.
- Tests:
  - `backend/tests/test_health.py`
  - `backend/tests/test_end_to_end.py`
  - `backend/tests/test_mqtt_ingest.py`

### SQLAlchemy
- Files/modules:
  - `backend/app/database.py`
  - `backend/app/models.py`
- API/endpoint: none; ORM models and session management power the backend persistence layer.
- Tests:
  - all backend tests that create tables using `database.Base.metadata.create_all(...)`

### Rule-based leak detection
- Files/modules:
  - `backend/app/services/leak_detection/rule_engine.py`
  - `backend/app/services/leak_detection/baseline.py`
  - `backend/app/services/leak_detection/incident_service.py`
- API/endpoint:
  - `GET /leaks` and `GET /leaks/active` return incidents created by the rule engine.
- Tests:
  - `backend/tests/test_leak_rules.py`
  - `backend/tests/test_end_to_end.py`
  - `backend/tests/test_ai_persistence.py`

### Z-score anomaly detection
- Files/modules:
  - `backend/app/ai/analyzer.py`
- API/endpoint: no direct endpoint; used internally during MQTT ingestion and leak incident creation.
- Tests:
  - `backend/tests/test_ai_analyzer.py`
  - `backend/tests/test_ai_persistence.py`

### Isolation Forest
- Files/modules:
  - `backend/app/ai/analyzer.py`
  - `backend/requirements.txt`
- API/endpoint: no direct endpoint; used internally by the AI analyzer.
- Tests:
  - `backend/tests/test_ai_analyzer.py`
  - `backend/tests/test_ai_persistence.py`

### AI persistence
- Files/modules:
  - `backend/app/models.py`
  - `backend/app/services/leak_detection/incident_service.py`
  - `backend/app/mqtt_ingest.py`
- API/endpoint:
  - `GET /leaks` and `GET /leaks/{incident_id}` expose persisted AI fields such as `ai_anomaly_score`, `ai_detected`, `ai_model`, `ai_reason`, and `detection_source`.
- Tests:
  - `backend/tests/test_ai_persistence.py`
  - `backend/tests/test_end_to_end.py`

### User leak reporting
- Files/modules:
  - `backend/app/routes/report.py`
  - `backend/app/models.py`
- API/endpoint:
  - `POST /leaks/report`
- Tests:
  - `backend/tests/test_report_api.py`

### Image upload
- Files/modules:
  - `backend/app/routes/report.py`
  - `backend/app/database.py` (`UPLOAD_DIR` creation)
- API/endpoint:
  - `POST /leaks/report` accepts multipart form data including a `photo` upload.
- Tests:
  - `backend/tests/test_report_api.py`

### Main water storage
- Files/modules:
  - `backend/app/routes/sensors.py`
  - `simulator/sensor_simulator.py`
  - `frontend/src/pages/Dashboard.tsx`
- API/endpoint:
  - `GET /sensors`
  - `GET /sensors/{sensor_id}/readings`
- Tests:
  - `backend/tests/test_storage_model.py`

### Water loss calculation
- Files/modules:
  - `simulator/sensor_simulator.py` (`estimate_water_loss_liters`)
  - `backend/app/services/leak_detection/incident_service.py` (`_estimate_loss_from_rate_lpm`)
  - `backend/app/routes/leaks.py`
- API/endpoint:
  - `GET /leaks` and `GET /leaks/active` return `estimated_loss_liters`.
- Tests:
  - `backend/tests/test_storage_model.py`
  - `backend/tests/test_end_to_end.py`

### React dashboard
- Files/modules:
  - `frontend/src/pages/Dashboard.tsx`
  - `frontend/src/services/api.ts`
  - `frontend/src/components/*`
- API/endpoint:
  - `GET /health`, `GET /sensors`, `GET /leaks`
- Tests:
  - build verification via `npm run build` succeeded in `frontend/`; there are no dedicated frontend unit tests in the repo.

### One-command startup
- Files/modules:
  - `scripts/start_demo.ps1`
  - `README.md`
- API/endpoint: none; startup script sets up Docker, waits for health, starts simulator, starts frontend.
- Tests:
  - there is no automated test for the script itself; its behavior is enforceable by the bootstrapping logic in the script and the app health checks in `backend/tests/test_health.py`.

## Partially implemented features

### Image classification
- Existing:
  - `backend/app/ai/vision/classifier.py` defines a small heuristic image classifier using Pillow-based brightness/contrast signals and returns labels such as `pipe_leak`, `tank_overflow`, `wet_wall`, `tap_drip`, and `unknown`.
- Missing:
  - No trained CNN or MobileNetV3 model, no model weights, no deep-learning pipeline, and no CV-specific benchmark or validation dataset.
  - The implementation is intentionally heuristic and safe, not a real ML vision model.

### Maintenance workflow
- Existing:
  - `backend/app/routes/leaks.py` has `PATCH /leaks/{incident_id}/resolve`.
  - `frontend/src/pages/Dashboard.tsx` and related components render a resolve action for active incidents.
- Missing:
  - No maintenance task management (create work order, assign technician, schedule repair, SLA tracking, maintenance history, or closure notes beyond a simple resolved status).
  - This is incident resolution, not a full maintenance workflow.

## Not implemented features

- Zone Risk Heatmap: no heatmap module, API, or frontend component exists in the repo.
- Leak localization: no coordinate-based or zone-precision localization logic or endpoint exists.
- Predictive leak risk: no predictive model or scoring system exists beyond real-time anomaly detection.
- Water demand forecasting: no forecasting model, API, or time-series prediction pipeline exists.
- Conservation recommendations: no recommendation engine or suggestions API exists.
- Conservation score: no scoring calculation or dashboard metric exists.
- Notifications: no email, SMS, push, or websocket notification system exists.
- CNN/MobileNetV3: no CNN or MobileNetV3 implementation or dependencies exist in the repo.
- Alembic migrations: no `alembic/` directory or migration scripts are present.
- Redis/Celery: no Redis or Celery config, worker, or integration exists.
- Kubernetes: no `kubernetes/`, `helm/`, or deployment manifests exist.
- LoRaWAN: no LoRaWAN integration or protocol handling exists.

## Notes

This repository is best understood as a demo/operations prototype: a real-time water-monitoring stack with MQTT ingestion, rule-based leak detection, AI-assisted anomaly scoring, PostgreSQL persistence, and a React dashboard. It contains several core capabilities, but the feature set stops short of multi-tenant maintenance operations, scalable ML deployments, and production infrastructure layers.
