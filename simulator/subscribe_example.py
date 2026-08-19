#!/usr/bin/env python3
"""Example MQTT subscriber for SmartWater Guardian simulator

Subscribes to swg/# and prints messages received.

Usage:
  python simulator/subscribe_example.py --broker localhost --port 1883
"""
import argparse
import json
import logging

try:
    import paho.mqtt.client as mqtt
except Exception:
    mqtt = None

log = logging.getLogger("swg.sub")


def on_connect(client, userdata, flags, rc):
    print("Connected to MQTT, subscribing to swg/#")
    client.subscribe("swg/#")


def on_message(client, userdata, msg):
    try:
        payload = msg.payload.decode('utf-8')
        obj = json.loads(payload)
    except Exception:
        payload = msg.payload
        obj = None
    print(f"{msg.topic} -> {obj if obj is not None else payload}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--broker", default="localhost")
    parser.add_argument("--port", type=int, default=1883)
    args = parser.parse_args()

    if mqtt is None:
        print("paho-mqtt not installed. Install with: pip install paho-mqtt")
        return

    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(args.broker, args.port)
    client.loop_forever()


if __name__ == '__main__':
    main()
