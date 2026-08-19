#!/bin/sh
set -e

# default services
POSTGRES_HOST=${POSTGRES_HOST:-postgres}
POSTGRES_PORT=${POSTGRES_PORT:-5432}
MQTT_HOST=${MQTT_HOST:-mqtt}
MQTT_PORT=${MQTT_PORT:-1883}

# Wait for services to be reachable
python /wait_for_services.py --hosts "$POSTGRES_HOST:$POSTGRES_PORT,$MQTT_HOST:$MQTT_PORT" --timeout 120

# Start the ASGI server
exec uvicorn app.asgi:app --host 0.0.0.0 --port 8000
