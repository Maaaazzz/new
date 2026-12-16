# ProofOps AI – ESP32 & ESP32-CAM IoT Setup Guide

## 1. Register the Device in ProofOps AI
1. Log in as Admin, Supervisor, or Technician.
2. Open **IoT Device Dashboard** -> tap **Register ESP32**.
3. Enter a unique `device_uid` (e.g., `ESP32-ELP-B2-01`), device type (`esp32` or `esp32_cam`), and configure the applicable sensors and acceptable `min`/`max` ranges for your work category.
4. Copy the generated `device_token` shown once after registration.

## 2. Flash ESP32 Sensor Node (`iot_firmware/esp32_sensor_node/esp32_sensor_node.ino`)
1. Open the sketch in Arduino IDE (with **ESP32 by Espressif Systems** board package installed).
2. Update `WIFI_SSID`, `WIFI_PASSWORD`, `SERVER_URL`, `DEVICE_UID`, and `DEVICE_TOKEN`.
3. Connect your category-specific sensors (temperature, voltage, current, pressure, humidity, vibration, proximity) to the configured GPIO pins.
4. Upload to the ESP32 and open Serial Monitor at `115200` baud to verify `HTTP 201` telemetry ingestion.

## 3. Flash ESP32-CAM (`iot_firmware/esp32_cam_node/esp32_cam_node.ino`)
1. Select **AI Thinker ESP32-CAM** in Arduino IDE.
2. Set `WIFI_SSID`, `WIFI_PASSWORD`, `SERVER_HOST`, `DEVICE_UID`, and `DEVICE_TOKEN`.
3. Flash and verify snapshots appear automatically in the linked Work Order's evidence list.

## 4. Optional MQTT Ingestion
Set `MQTT_ENABLED=true` and `MQTT_BROKER_HOST` in `backend/.env`. Devices can publish JSON payloads containing `device_uid`, `device_token`, `work_order_id`, and `readings` to `proofops/iot/<device_uid>/readings`.

## 5. Simulation Mode (When Hardware Is Unavailable)
Run the simulator script (explicitly marks all readings `is_simulated=True`):
```powershell
backend\.venv\Scripts\python.exe iot_firmware\simulator\esp32_simulator.py `
  --base-url http://127.0.0.1:8000 `
  --device-uid ESP32-ELP-B2-01 `
  --device-token <YOUR_DEVICE_TOKEN> `
  --work-order-id 1
```
