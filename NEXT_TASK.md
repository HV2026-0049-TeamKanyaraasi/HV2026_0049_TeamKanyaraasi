# NEXT TASK

Goal: keep the hackathon prototype stable, highly demoable, and easy to start from a single command.

## Current focus
- Maintain the live dashboard and demo stack with the one-command startup script.
- Keep the frontend visual hierarchy clear for judges and non-technical viewers.
- Preserve the deterministic rule engine and AI anomaly metadata flow.

## One command
powershell -ExecutionPolicy Bypass -File .\scripts\start_demo.ps1

Optional scenario:
powershell -ExecutionPolicy Bypass -File .\scripts\start_demo.ps1 -Scenario pipe_burst

## Immediate validation
- Backend tests: python -m pytest -q
- Frontend build: npm run build
- Live health: http://127.0.0.1:8000/health
- Live dashboard: http://127.0.0.1:5173/

## Notes
- Keep inspection and demo steps simple and reliable.
- Do not add unnecessary new subsystems or dependencies.
- The current prototype remains a simulated telemetry environment suitable for a live demo.
