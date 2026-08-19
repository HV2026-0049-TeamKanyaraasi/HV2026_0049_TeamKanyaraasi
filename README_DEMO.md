SmartWater Guardian — One-command E2E Demo

This document explains how to run the complete local end-to-end demo:
Simulator → Mosquitto → Backend → Postgres → Leak Detection → API → Frontend

Prerequisites
- Docker Desktop (or docker + docker-compose available on PATH)
- Python 3.10+ (to run helper scripts and the simulator locally)
- Node.js + npm (to run the frontend)

One-command demo (Windows)
- Open PowerShell in the repository root and run:
  .\scripts\run_demo.ps1
- To leave the stack running for a live demo:
  .\scripts\run_demo.ps1 -KeepRunning

One-command demo (Linux/macOS)
- Open a shell in the repo root and run:
  ./scripts/run_demo.sh

What the scripts do
1. verify Docker and docker-compose are available
2. create .env from .env.example if missing (will not overwrite an existing .env)
3. validate docker compose configuration
4. start the Docker stack (postgres, mosquitto, backend, optionally simulator)
5. wait for backend /health to report db:true and mqtt:true (bounded timeout)
6. start the simulator (normal) and verify readings arrive
7. trigger pipe_burst scenario and wait for leak detection
8. query /leaks/active and print detected incidents

Diagnostics and failures
- If Docker is not available, scripts will print "DOCKER NOT AVAILABLE"
- If backend or services fail, scripts print logs and exit with a non-zero code

Notes
- The scripts do not destroy containers by default. If you want to stop the stack, run:
  docker compose down
- The demo depends on services running in Docker. If you run the backend on your host instead, set LOCAL_DATABASE_URL and adjust .env accordingly.

Files created by automation
- scripts/run_demo.ps1
- scripts/run_demo.sh
- scripts/wait_for_services.py

If you need help running the demo locally, provide the command output and I will help troubleshoot."}```json```