"""Manual smoke test: submit readings and query leaks API.

Usage:
  python backend/smoke_test.py

This script directly calls process_mqtt_message to simulate MQTT ingestion, then prints a curl line to query a running API at SWG_API_URL or default localhost:8000.
"""
import os
import sys
import json
from datetime import datetime, timezone
import time

# allow running from repo root
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

from app.mqtt_ingest import process_mqtt_message
from app.database import SessionLocal

API_URL = os.environ.get('SWG_API_URL', 'http://127.0.0.1:8000')


def main():
    db = SessionLocal()
    try:
        # create test building/zone/sensor
        b_name = 'smoke_b'
        z_name = 'smoke_z'
        s_id = 'smoke_s'

        topic = f'swg/{b_name}/{z_name}/flow_rate'
        ts = datetime.now(timezone.utc).isoformat()
        normal = json.dumps({
            'sensor_id': s_id,
            'building_id': b_name,
            'zone_id': z_name,
            'timestamp': ts,
            'value': 0.5,
            'unit': 'L/min'
        })
        print('Submitting normal reading...')
        print(process_mqtt_message(db, topic, normal))

        time.sleep(0.5)

        ts2 = datetime.now(timezone.utc).isoformat()
        spike = json.dumps({
            'sensor_id': s_id,
            'building_id': b_name,
            'zone_id': z_name,
            'timestamp': ts2,
            'value': 120.0,
            'unit': 'L/min'
        })
        print('Submitting spike reading...')
        print(process_mqtt_message(db, topic, spike))

        # query API (simple curl suggestion)
        print('\nNow query the API for active leaks:')
        print(f'curl {API_URL}/leaks/active')
        print('Or open in browser')

    finally:
        db.close()


if __name__ == '__main__':
    main()
