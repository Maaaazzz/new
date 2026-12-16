/*
 * ProofOps AI - ESP32-CAM Visual Evidence Capture Firmware
 * Captures JPEG frame from AI-Thinker ESP32-CAM and uploads via multipart/form-data
 * to /api/v1/iot/devices/{device_uid}/esp32-cam/upload with X-Device-Token auth.
 */

#include "esp_camera.h"
#include <WiFi.h>
#include <WiFiClient.h>

const char* WIFI_SSID    = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD= "YOUR_WIFI_PASSWORD";
const char* SERVER_HOST  = "192.168.1.50";
const int   SERVER_PORT  = 8000;
const char* DEVICE_UID   = "ESP32CAM-01";
const char* DEVICE_TOKEN = "YOUR_DEVICE_TOKEN_FROM_PROOFOPS";

// AI-Thinker ESP32-CAM pin map
#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27
#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5
#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22

void setup() {
  Serial.begin(115200);
  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer   = LEDC_TIMER_0;
  config.pin_d0       = Y2_GPIO_NUM;
  config.pin_d1       = Y3_GPIO_NUM;
  config.pin_d2       = Y4_GPIO_NUM;
  config.pin_d3       = Y5_GPIO_NUM;
  config.pin_d4       = Y6_GPIO_NUM;
  config.pin_d5       = Y7_GPIO_NUM;
  config.pin_d6       = Y8_GPIO_NUM;
  config.pin_d7       = Y9_GPIO_NUM;
  config.pin_xclk     = XCLK_GPIO_NUM;
  config.pin_pclk     = PCLK_GPIO_NUM;
  config.pin_vsync    = VSYNC_GPIO_NUM;
  config.pin_href     = HREF_GPIO_NUM;
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn     = PWDN_GPIO_NUM;
  config.pin_reset    = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;
  config.frame_size   = FRAMESIZE_SVGA;
  config.jpeg_quality = 12;
  config.fb_count     = 1;

  if (esp_camera_init(&config) != ESP_OK) {
    Serial.println("Camera init failed!");
    return;
  }

  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWi-Fi Ready: " + WiFi.localIP().toString());
}

void captureAndUpload() {
  camera_fb_t* fb = esp_camera_fb_get();
  if (!fb) {
    Serial.println("Camera capture failed");
    return;
  }

  WiFiClient client;
  if (client.connect(SERVER_HOST, SERVER_PORT)) {
    String boundary = "----ProofOpsBoundary7MA4YWxkTrZu0gW";
    String head = "--" + boundary + "\r\nContent-Disposition: form-data; name=\"evidence_type\"\r\n\r\niot_snapshot\r\n"
                + "--" + boundary + "\r\nContent-Disposition: form-data; name=\"file\"; filename=\"esp32cam.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n";
    String tail = "\r\n--" + boundary + "--\r\n";

    uint32_t totalLen = head.length() + fb->len + tail.length();
    String path = "/api/v1/iot/devices/" + String(DEVICE_UID) + "/esp32-cam/upload";

    client.println("POST " + path + " HTTP/1.1");
    client.println("Host: " + String(SERVER_HOST) + ":" + String(SERVER_PORT));
    client.println("X-Device-Token: " + String(DEVICE_TOKEN));
    client.println("Content-Type: multipart/form-data; boundary=" + boundary);
    client.println("Content-Length: " + String(totalLen));
    client.println();
    client.print(head);
    client.write(fb->buf, fb->len);
    client.print(tail);

    Serial.println("Uploaded ESP32-CAM snapshot.");
    client.stop();
  } else {
    Serial.println("Connection to ProofOps server failed.");
  }
  esp_camera_fb_return(fb);
}

void loop() {
  captureAndUpload();
  delay(30000); // Capture every 30s
}
