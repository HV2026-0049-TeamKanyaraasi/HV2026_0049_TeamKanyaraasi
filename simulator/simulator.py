"""Simple sensor simulator that can publish to MQTT or POST to backend for dev.
"""
import time
import json
import random
import os
import argparse

try:
    import paho.mqtt.client as mqtt
    _have_mqtt = True
except Exception:
    mqtt = None
    _have_mqtt = False

import httpx

BROKER = os.environ.get('MQTT_BROKER', 'localhost')
PORT = int(os.environ.get('MQTT_PORT', '1883'))


def mqtt_mode(sensor_id: int, interval: float):
    if not _have_mqtt:
        print('paho-mqtt not installed; install or use --http')
        return
    client = mqtt.Client()
    client.connect(BROKER, PORT)
    client.loop_start()
    try:
        while True:
            payload = {'sensor_id': sensor_id, 'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'value': round(random.uniform(0,100),2)}
            topic = f'sensors/{sensor_id}/reading'
            client.publish(topic, json.dumps(payload))
            print('published', topic, payload)
            time.sleep(interval)
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


def http_mode(sensor_id: int, interval: float, backend_url: str):
    client = httpx.Client(timeout=5.0)
    try:
        while True:
            payload = {'sensor_id': sensor_id, 'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'value': round(random.uniform(0,100),2)}
            try:
                r = client.post(backend_url, json=payload)
                print('posted', backend_url, r.status_code)
            except Exception as e:
                print('http post failed', e)
            time.sleep(interval)
    except KeyboardInterrupt:
        pass
    finally:
        client.close()


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--sensor-id', type=int, default=1)
    p.add_argument('--interval', type=float, default=2.0)
    p.add_argument('--http', action='store_true')
    p.add_argument('--backend-url', type=str, default='http://127.0.0.1:8000/readings')
    args = p.parse_args()
    if args.http:
        http_mode(args.sensor_id, args.interval, args.backend_url)
    else:
        mqtt_mode(args.sensor_id, args.interval)
