Sensor simulator
=================

This simulator publishes realistic sensor readings to an MQTT broker.

Topics:
  swg/{building_id}/{zone_id}/{sensor_type}

Supported sensor_type values:
  - flow_rate (L/min)
  - tank_level (%)
  - pressure_bar (bar)
  - temperature_c (C)

Payload:
  JSON object with keys: sensor_id, building_id, zone_id, timestamp (ISO UTC), value, unit

Scenarios:
  normal, high_consumption, slow_leak, night_leak, pipe_burst, tank_overflow, pressure_drop, sensor_failure

Quick start (MQTT broker running locally):

1. Ensure paho-mqtt is installed in your Python environment:
   pip install paho-mqtt

2. Run simulator (example):
   python simulator\sensor_simulator.py --scenario normal --interval 2.0 --building-id b-1 --zone-id z-1 --sensor-id s-1

3. Subscribe to messages using mosquitto_sub (if installed):
   mosquitto_sub -h localhost -t 'swg/#' -v

Subscriber example (Python):
   python simulator\subscribe_example.py --broker localhost --port 1883

Deterministic demo mode:
  Use --demo to make random values reproducible for demos:
    python simulator\sensor_simulator.py --scenario pipe_burst --demo

Notes:
- The simulator will attempt to reconnect to the broker on disconnect.
- Clean shutdown: Ctrl-C stops the simulator and disconnects the client.
- Interval is in seconds and controls how often sensor values are published.
