/*
 * ProofOps AI - Universal ESP32 Sensor Telemetry Firmware
 * Supports HTTP REST ingestion (with X-Device-Token auth) and optional MQTT publishing.
 * Configure sensors dynamically in the ProofOps AI Admin / IoT Dashboard.
 */

#include <WiFi.h>
#include <HTTPClient.h>

// ======== CONFIGURATION ========
const char* WIFI_SSID     = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// Backend REST Endpoint (HTTP or HTTPS)
const char* SERVER_URL    = "http://192.168.1.50:8000/api/v1/iot/readings/ingest";
const char* DEVICE_UID    = "ESP32-ELP-B2-01";
const char* DEVICE_TOKEN  = "YOUR_DEVICE_TOKEN_FROM_PROOFOPS";
const long  WORK_ORDER_ID = 1; // Set > 0 to bind to a specific work order, or 0 for assigned WO

// Sensor Pins (adapt to your attached physical sensors)
const int TEMP_ADC_PIN     = 34; // Analog temperature / NTC / LM35
const int VOLTAGE_ADC_PIN  = 35; // Voltage divider sensor
const int CURRENT_ADC_PIN  = 32; // ACS712 / CT current sensor
const int VIBRATION_PIN    = 33; // SW-420 / piezo vibration input

unsigned long lastSendMs = 0;
const unsigned long SEND_INTERVAL_MS = 10000; // 10 seconds

float readCalibratedVoltage(int pin, float scaleFactor) {
  int raw = analogRead(pin);
  return (raw / 4095.0f) * 3.3f * scaleFactor;
}

void setup() {
  Serial.begin(115200);
  pinMode(VIBRATION_PIN, INPUT);

  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to Wi-Fi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWi-Fi Connected. IP: " + WiFi.localIP().toString());
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.reconnect();
    delay(2000);
    return;
  }

  unsigned long now = millis();
  if (now - lastSendMs >= SEND_INTERVAL_MS) {
    lastSendMs = now;

    // Example sensor conversions; calibrate to your specific sensor datasheet
    float tempC     = readCalibratedVoltage(TEMP_ADC_PIN, 100.0f);
    float lineVolts = readCalibratedVoltage(VOLTAGE_ADC_PIN, 100.0f);
    float currentA  = readCalibratedVoltage(CURRENT_ADC_PIN, 10.0f);
    float vibration = digitalRead(VIBRATION_PIN) == HIGH ? 1.0f : 0.0f;

    String payload = "{";
    payload += "\"device_uid\":\"" + String(DEVICE_UID) + "\",";
    if (WORK_ORDER_ID > 0) {
      payload += "\"work_order_id\":" + String(WORK_ORDER_ID) + ",";
    }
    payload += "\"is_simulated\":false,";
    payload += "\"readings\":[";
    payload += "{\"sensor_key\":\"temperature\",\"sensor_value\":" + String(tempC, 2) + ",\"unit\":\"C\"},";
    payload += "{\"sensor_key\":\"voltage\",\"sensor_value\":" + String(lineVolts, 2) + ",\"unit\":\"V\"},";
    payload += "{\"sensor_key\":\"current\",\"sensor_value\":" + String(currentA, 2) + ",\"unit\":\"A\"},";
    payload += "{\"sensor_key\":\"vibration\",\"sensor_value\":" + String(vibration, 1) + ",\"unit\":\"state\"}";
    payload += "]}";

    HTTPClient http;
    http.begin(SERVER_URL);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-Device-Token", DEVICE_TOKEN);

    int code = http.POST(payload);
    Serial.printf("POST %s -> HTTP %d\n", SERVER_URL, code);
    if (code > 0) {
      Serial.println(http.getString());
    }
    http.end();
  }
}
