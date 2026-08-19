#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "SmartWater Guardian — E2E demo runner"

# Check docker
if ! command -v docker >/dev/null 2>&1; then
  echo "DOCKER NOT AVAILABLE"
  exit 10
fi
if ! docker --version >/dev/null 2>&1; then
  echo "DOCKER NOT AVAILABLE"
  exit 10
fi

if ! command -v docker-compose >/dev/null 2>&1 && ! docker compose version >/dev/null 2>&1; then
  echo "DOCKER COMPOSE NOT AVAILABLE"
  exit 11
fi

# prepare .env if missing
if [ ! -f .env ]; then
  if [ -f .env.example ]; then
    echo "Creating .env from .env.example"
    cp .env.example .env
  else
    echo ".env.example missing — please create .env before running"
    exit 2
  fi
else
  echo ".env exists — will not overwrite"
fi

# Validate docker-compose config
echo "Validating docker compose configuration..."
if docker compose config >/dev/null 2>&1; then
  echo "docker compose config OK"
else
  echo "docker compose config FAILED"
  docker compose config || true
  exit 3
fi

# start stack
echo "Starting docker compose stack"
docker compose up --build -d

# wait for services using python helper
PYTHON=$(command -v python3 || command -v python || true)
if [ -z "$PYTHON" ]; then
  echo "Python not available to run wait_for_services.py"
  exit 4
fi

echo "Waiting for services to report healthy (db + mqtt)..."
$PYTHON scripts/wait_for_services.py --health-url http://127.0.0.1:8000/health --mqtt-host mosquitto --mqtt-port 1883 --timeout 180
RC=$?
if [ $RC -ne 0 ]; then
  echo "BACKEND NOT READY or MQTT not ready"
  docker compose ps
  docker compose logs --tail=100 backend || true
  docker compose logs --tail=100 mosquitto || true
  docker compose logs --tail=100 postgres || true
  exit 5
fi

echo "Services are healthy. Starting simulator (normal scenario)"
# Simulators running on the host should connect to the forwarded broker port on localhost.
BROKER_HOST=localhost
# run simulator in background on host
$PYTHON simulator/sensor_simulator.py --host ${BROKER_HOST} --port 1883 --scenario normal --building bldg1 --zone z1 --interval 1.0 &
SIM_PID=$!
echo "Simulator started (pid=$SIM_PID)"

# allow some time to ingest normal readings
sleep 10

# check that readings are being ingested by querying sensors
echo "Verifying that sensor readings arrived..."
HEALTH_JSON=$(curl -sS http://127.0.0.1:8000/health || true)
echo "Health: $HEALTH_JSON"
SENSORS_JSON=$(curl -sS http://127.0.0.1:8000/sensors || true)
if [ -z "$SENSORS_JSON" ] || [ "$SENSORS_JSON" = "[]" ]; then
  echo "Sensor data not found yet. Please check simulator and backend logs."
  docker compose logs --tail=100 backend || true
  exit 6
fi

echo "Sensors found. Triggering pipe_burst scenario"
# stop host simulator and start a pipe_burst simulator
kill $SIM_PID || true
$PYTHON simulator/sensor_simulator.py --host ${BROKER_HOST} --port 1883 --scenario pipe_burst --building bldg1 --zone z1 --interval 0.5 &
SIM_PID=$!

# allow detection time
sleep 15

# query active leaks
ACTIVE=$(curl -sS http://127.0.0.1:8000/leaks/active || true)
if [ -z "$ACTIVE" ] || [ "$ACTIVE" = "[]" ]; then
  echo "LEAK DETECTION FAILED"
  docker compose logs --tail=200 backend || true
  exit 7
fi

echo "Active leaks: $ACTIVE"

# print summary
echo "====================================="
echo "SMARTWATER GUARDIAN DEMO SUCCESS"
echo "Backend : OK"
echo "PostgreSQL : OK"
echo "Mosquitto : OK"
echo "MQTT Listener : OK"
echo "Sensor Data : OK"
echo "Leak Detection: OK"

echo "Incident(s):"
echo "$ACTIVE"

# by default stop simulator but leave stack running; if caller wants to stop, they can docker compose down
kill $SIM_PID || true

exit 0
