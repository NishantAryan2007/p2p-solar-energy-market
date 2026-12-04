# Step 7: MQTT device layer (done)
- New: app/protocol.py (topics, Tick, MeterReading), app/bus.py (MessageBus; MqttBus and InMemoryBus),
  app/device.py (HouseDevice), app/config.py, app/runtime.py, scripts/run_devices.py.
- Engine rewritten: step() publishes grid/clock, waits for readings on grid/house/+/reading
  (2 s timeout), then runs the auction. Missing devices are listed in the interval record.
- Status: retained grid/house/<id>/status with Last Will. GET /devices shows it.
- Tests: in-memory bus for unit tests (63); real-broker tests with `pytest -m integration` (2).
- Env: MICROGRID_BUS=mqtt|memory, MQTT_HOST, MQTT_PORT, MICROGRID_SPAWN_DEVICES=1|0.
- IoT layers: Perception = HouseDevice, Network = MQTT over TCP via Mosquitto,
  Processing = engine + market + ledger, Application = React dashboard.
- Not yet: device status badges in the dashboard.
- Dashboard shows device badges and missing-device warning.

## Demo: devices as a separate process
- Backend: `$env:MICROGRID_SPAWN_DEVICES = "0"; python -m uvicorn app.main:app --reload`
- Devices: `python -m scripts.run_devices` (own terminal). Frontend: `npm run dev`.
- Crash demo: kill the devices terminal. Badges turn red (Last Will), Market shows "No reading from".
  Restart run_devices and they turn green again.
- Never run run_devices while the backend also spawns devices (duplicate client IDs).
- Fixed: run_devices uses a time.sleep loop because Event().wait() ignores Ctrl+C on Windows.