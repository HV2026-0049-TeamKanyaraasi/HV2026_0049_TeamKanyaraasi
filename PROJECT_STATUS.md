# SmartWater Guardian — Project Status

## Current status
- Docker stack operational
- PostgreSQL healthy
- MQTT healthy
- FastAPI backend healthy
- Simulator running and producing telemetry
- Rule-based detection remains the primary fallback
- Isolation Forest is live when dependencies are available
- User leak reporting and file upload flow implemented and verified
- React dashboard is live and presents real backend data
- Backend tests: 38 passed, 0 failed
- Frontend build: successful
- Repository import layout normalized for test runs from project root (no shim packages required)

## One-command startup
powershell -ExecutionPolicy Bypass -File .\scripts\start_demo.ps1

Optional scenario:
powershell -ExecutionPolicy Bypass -File .\scripts\start_demo.ps1 -Scenario pipe_burst

## Demo focus
- Simulated tank storage and water loss are shown on the dashboard.
- Main water capacity defaults to 10,000 liters via TANK_CAPACITY_LITERS.
- Prototype tank level is simulated; real deployment would replace it with a physical sensor.
- The system is optimized for reliable presentation, not broader production scaling.

## Limitations
- No formal migration framework is currently implemented.
- Computer vision is heuristic and lightweight rather than a deep-learning model.
- Storage and telemetry values are simulated for the prototype environment.
