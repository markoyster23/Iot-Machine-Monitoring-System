/*
 * NILPETER - Smart IoT Motor Health Monitoring System (Mixed-Sensor Wokwi Prototype)
 * ESP32 DevKit V1 Arduino C++ Firmware
 *
 * Hardware Architecture:
 *   1. MPU6050 (I2C: SDA = GPIO21, SCL = GPIO22) -> 3-axis acceleration (ax, ay, az in m/s^2)
 *   2. DS18B20 (OneWire Data = GPIO4, 4.7k pull-up) -> Temperature (deg C)
 *   3. Potentiometer (ADC1 = GPIO34) -> Simulated Motor Current (0.0 - 10.0 A)
 *   4. Built-in Status LED (GPIO2) -> Local warning/fault indicator
 *
 * Libraries required in Arduino IDE / Wokwi:
 *   - WiFi (ESP32 built-in)
 *   - Wire (ESP32 built-in)
 *   - PubSubClient (by Nick O'Leary)
 *   - ArduinoJson (by Benoit Blanchon, v6 or v7)
 *   - Adafruit MPU6050 + Adafruit Unified Sensor
 *   - OneWire + DallasTemperature
 */

#include <WiFi.h>
#include <Wire.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <math.h>

// -------------------- Configuration --------------------
const char* WIFI_SSID     = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";

const char* MQTT_BROKER   = "broker.hivemq.com";
const int   MQTT_PORT     = 1883;
const char* MQTT_TOPIC    = "nilpeter/m01/motor/telemetry";
const char* MACHINE_ID    = "M-01";

// Pin Definitions
const int PIN_I2C_SDA     = 21;
const int PIN_I2C_SCL     = 22;
const int PIN_DS18B20     = 4;
const int PIN_CURRENT_POT = 34;
const int PIN_STATUS_LED  = 2;

// Illustrative warning thresholds (NOT validated industrial specifications)
const float ACCEL_DEV_WARNING = 2.0f;  // m/s^2 deviation from static rest
const float TEMP_WARNING      = 60.0f; // deg C
const float CURR_WARNING      = 7.0f;  // A (simulated)

const unsigned long PUBLISH_INTERVAL_MS = 2000;

WiFiClient espClient;
PubSubClient mqttClient(espClient);
Adafruit_MPU6050 mpu;
OneWire oneWire(PIN_DS18B20);
DallasTemperature ds18b20(&oneWire);

bool mpuReady = false;
unsigned long lastPublishMs = 0;

// -------------------- Helper Functions --------------------
float mapFloat(int rawAdc, float outMin, float outMax) {
  float normalized = (float)rawAdc / 4095.0f;
  return outMin + normalized * (outMax - outMin);
}

void initMPU6050() {
  if (mpu.begin(0x68, &Wire)) {
    mpu.setAccelerometerRange(MPU6050_RANGE_8_G);
    mpu.setGyroRange(MPU6050_RANGE_500_DEG);
    mpu.setFilterBandwidth(MPU6050_BAND_21_HZ);
    mpuReady = true;
    Serial.println("[MPU6050] Initialized over I2C (GPIO21/GPIO22).");
  } else {
    mpuReady = false;
    Serial.println("[MPU6050] Not detected. Will retry and report disconnected state.");
  }
}

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;

  Serial.print("Connecting to WiFi");
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) {
    delay(400);
    Serial.print(".");
  }
  Serial.println("\nWiFi connected. IP: " + WiFi.localIP().toString());
}

void reconnectMQTT() {
  while (!mqttClient.connected()) {
    Serial.print("Connecting to MQTT broker...");
    String clientId = "esp32-nilpeter-m01-" + String(random(1000, 9999));
    if (mqttClient.connect(clientId.c_str())) {
      Serial.println("connected.");
    } else {
      Serial.print("failed, rc=");
      Serial.print(mqttClient.state());
      Serial.println(" retrying in 3s...");
      delay(3000);
    }
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_STATUS_LED, OUTPUT);
  analogReadResolution(12); // 0..4095

  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  initMPU6050();

  ds18b20.begin();
  ds18b20.setWaitForConversion(true);

  connectWiFi();
  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
}

void loop() {
  connectWiFi();
  if (!mqttClient.connected()) {
    reconnectMQTT();
  }
  mqttClient.loop();

  unsigned long now = millis();
  if (now - lastPublishMs >= PUBLISH_INTERVAL_MS) {
    lastPublishMs = now;

    // 1. Read MPU6050 3-axis acceleration (m/s^2)
    float ax = 0.0f, ay = 0.0f, az = 0.0f;
    bool mpuOk = false;
    if (!mpuReady) {
      initMPU6050();
    }
    if (mpuReady) {
      sensors_event_t a, g, tempMpu;
      if (mpu.getEvent(&a, &g, &tempMpu)) {
        ax = a.acceleration.x;
        ay = a.acceleration.y;
        az = a.acceleration.z;
        if (!isnan(ax) && !isnan(ay) && !isnan(az)) {
          mpuOk = true;
        }
      } else {
        mpuReady = false;
      }
    }

    // 2. Read DS18B20 temperature (deg C)
    ds18b20.requestTemperatures();
    float tempC = ds18b20.getTempCByIndex(0);
    bool dsOk = (tempC != DEVICE_DISCONNECTED_C) && !isnan(tempC) && (tempC > -55.0f) && (tempC < 125.0f);

    // 3. Read Potentiometer on GPIO34 -> Simulated Motor Current (0 - 10 A)
    int rawCurr = analogRead(PIN_CURRENT_POT);
    float simCurrent = mapFloat(rawCurr, 0.0f, 10.0f);

    // Local status LED indicator
    float accelPeakDev = mpuOk ? fmaxf(fabsf(ax), fmaxf(fabsf(ay), fabsf(az - 9.81f))) : 0.0f;
    bool abnormal = !mpuOk || !dsOk ||
                    (accelPeakDev >= ACCEL_DEV_WARNING) ||
                    (tempC >= TEMP_WARNING) ||
                    (simCurrent >= CURR_WARNING);
    digitalWrite(PIN_STATUS_LED, abnormal ? HIGH : LOW);

    // Build JSON payload matching backend schema
    StaticJsonDocument<384> doc;
    doc["machine_id"] = MACHINE_ID;

    if (mpuOk) {
      doc["ax"] = roundf(ax * 100.0f) / 100.0f;
      doc["ay"] = roundf(ay * 100.0f) / 100.0f;
      doc["az"] = roundf(az * 100.0f) / 100.0f;
    } else {
      doc["ax"] = nullptr;
      doc["ay"] = nullptr;
      doc["az"] = nullptr;
    }

    if (dsOk) {
      doc["temperature"] = roundf(tempC * 10.0f) / 10.0f;
    } else {
      doc["temperature"] = nullptr;
    }

    doc["current"] = roundf(simCurrent * 100.0f) / 100.0f;

    JsonObject sensors = doc.createNestedObject("sensors");
    sensors["mpu6050_ok"] = mpuOk;
    sensors["ds18b20_ok"] = dsOk;
    sensors["current_pot_ok"] = true;

    char payload[384];
    serializeJson(doc, payload);

    bool ok = mqttClient.publish(MQTT_TOPIC, payload);
    Serial.print(ok ? "[MQTT OK] " : "[MQTT FAIL] ");
    Serial.println(payload);
  }
}
