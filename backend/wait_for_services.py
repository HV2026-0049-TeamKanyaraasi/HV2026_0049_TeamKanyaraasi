#!/usr/bin/env python3
import socket
import time
import argparse

parser = argparse.ArgumentParser()
parser.add_argument('--hosts', required=True, help='comma-separated host:port list')
parser.add_argument('--timeout', type=int, default=60)
args = parser.parse_args()

hosts = []
for part in args.hosts.split(','):
    h, p = part.split(':')
    hosts.append((h, int(p)))

start = time.time()
for host, port in hosts:
    while True:
        try:
            s = socket.create_connection((host, port), timeout=2)
            s.close()
            print(f"Connected to {host}:{port}")
            break
        except Exception as e:
            if time.time() - start > args.timeout:
                print(f"Timeout waiting for {host}:{port}")
                raise SystemExit(1)
            print(f"Waiting for {host}:{port}...")
            time.sleep(1)
print("All hosts available")
