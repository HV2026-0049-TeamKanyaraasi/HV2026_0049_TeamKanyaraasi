# SmartWater Guardian

Smart Water Usage Monitoring, Leakage Reporting & Conservation Management System.

## Live demo

One-command presentation startup:

powershell -ExecutionPolicy Bypass -File .\scripts\start_demo.ps1

Optional scenario override:

powershell -ExecutionPolicy Bypass -File .\scripts\start_demo.ps1 -Scenario pipe_burst

The script automatically:
- verifies Docker + Docker Compose
- creates .env from .env.example when needed
- starts the Docker stack
- waits for PostgreSQL + MQTT + backend health
- launches the simulator
- starts the frontend dashboard
- opens the dashboard in the browser
- leaves the stack ready for presentation

## Architecture
- MQTT simulator / virtual sensors
- Mosquitto broker
- LiveMQTTListener
- FastAPI backend
- PostgreSQL storage
- Rule engine + Isolation Forest anomaly detection
- Leak incident API and React dashboard

## Main runtime values
- Default main storage capacity: 10,000 liters
- Configured through TANK_CAPACITY_LITERS
- Prototype tank readings are simulated and intended for demo/validation use

## Notes
- Rule-based detection remains the reliable fallback.
- AI adds anomaly metadata and explanatory context when available.
- The lightweight vision classifier is heuristic and safe; it does not claim to be a deep-learning vision model.
- The project is optimized for a stable hackathon/demo workflow rather than long-term enterprise deployment.
