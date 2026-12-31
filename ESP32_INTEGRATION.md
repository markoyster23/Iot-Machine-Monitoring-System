# ESP32 & Wokwi Integration Guide (Mixed-Sensor Architecture)

## Hardware & Wokwi Wiring (ESP32 DevKit V1)

| Component | Interface / Signal | ESP32 Pin | Notes |
| --- | --- | --- | --- |
| **MPU6050** | I2C `SDA` | `GPIO 21` | 3-axis acceleration (`ax`, `ay`, `az` in `m/s²`) |
| **MPU6050** | I2C `SCL` | `GPIO 22` | `VCC = 3.3V`, `GND = GND` |
| **DS18B20** | OneWire `DQ` | `GPIO 4` | Requires `4.7 kΩ` pull-up resistor to `3.3V` |
| **Potentiometer** | Analog `ADC1` | `GPIO 34` | Simulates motor current (`0.0 – 10.0 A` only) |
| **Status LED** | Digital Out | `GPIO 2` | Built-in LED; lights on warning or sensor fault |

## Required Arduino / Wokwi Libraries

- `PubSubClient` (Nick O'Leary)
- `ArduinoJson` (Benoit Blanchon)
- `Adafruit MPU6050` + `Adafruit Unified Sensor`
- `OneWire` + `DallasTemperature`

## MQTT Configuration & Payload Format

- **Broker:** `broker.hivemq.com` (port `1883`)
- **Topic:** `nilpeter/m01/motor/telemetry`
- **Payload Format (JSON):**

```json
{
  "machine_id": "M-01",
  "ax": 0.14,
  "ay": -0.09,
  "az": 9.81,
  "temperature": 44.2,
  "current": 4.35,
  "sensors": {
    "mpu6050_ok": true,
    "ds18b20_ok": true,
    "current_pot_ok": true
  }
}
```

If the MPU6050 or DS18B20 is disconnected (`DEVICE_DISCONNECTED_C` / `-127.0` or I2C failure), the firmware sets the corresponding axis/temperature to `null` and `*_ok` to `false`. The backend and dashboard handle this safely without raising false threshold alarms.

## Connecting Wokwi to the Dashboard

1. Load `firmware/nilpeter_motor_monitor.ino` into your Wokwi ESP32 DevKit V1 project.
2. Start the Wokwi simulation and confirm `[MQTT OK]` JSON lines in the Serial Monitor.
3. In the Streamlit sidebar, switch **Monitoring Mode** to **Connected** and click **Connect**.
