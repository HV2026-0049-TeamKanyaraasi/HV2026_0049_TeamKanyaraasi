#!/usr/bin/env python3
"""
Wait-for-services helper for SmartWater Guardian demo.
Usage: python scripts/wait_for_services.py --health-url http://127.0.0.1:8000/health --timeout 180

Checks:
 - HTTP health endpoint until db and mqtt are true
 - returns 0 on success
 - prints progress and exits non-zero on timeout
"""
import argparse
import json
import socket
import sys
import time
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError


def check_health(url: str):
    try:
        req = Request(url, headers={"Accept": "application/json"})
        with urlopen(req, timeout=5) as resp:
            data = resp.read().decode('utf-8')
            obj = json.loads(data)
            db_ok = bool(obj.get('db'))
            mqtt_ok = bool(obj.get('mqtt'))
            return db_ok, mqtt_ok, obj
    except (URLError, HTTPError, socket.timeout, ValueError):
        return False, False, None


def tcp_connect(host: str, port: int, timeout=3):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--health-url', default='http://127.0.0.1:8000/health')
    ap.add_argument('--mqtt-host', default='localhost')
    ap.add_argument('--mqtt-port', type=int, default=1883)
    ap.add_argument('--timeout', type=int, default=180)
    args = ap.parse_args()

    hosts = []
    if args.mqtt_host:
        hosts.append(args.mqtt_host)
    if args.mqtt_host != 'localhost':
        hosts.append('localhost')
    if args.mqtt_host != '127.0.0.1':
        hosts.append('127.0.0.1')

    deadline = time.time() + args.timeout
    last_health = None
    print(f"Waiting for services up to {args.timeout}s...")
    while time.time() < deadline:
        db_ok, mqtt_ok, obj = check_health(args.health_url)
        if obj is not None:
            print(f"Health: db={db_ok} mqtt={mqtt_ok}")
            last_health = obj
            if db_ok and mqtt_ok:
                print("Health OK: db and mqtt available")
                for host in dict.fromkeys(hosts):
                    mqtt_tcp = tcp_connect(host, args.mqtt_port)
                    if mqtt_tcp:
                        print(f"MQTT broker reachable at {host}:{args.mqtt_port}")
                        return 0
                    else:
                        print(f"MQTT broker not reachable at {host}:{args.mqtt_port} (will keep waiting)")
        else:
            print("Health endpoint not reachable yet")
        time.sleep(3)
    print("Timeout waiting for services")
    if last_health is not None:
        print("Last health response:", last_health)
    return 2

if __name__ == '__main__':
    sys.exit(main())
