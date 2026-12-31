# NILPETER | Smart IoT Motor Health Monitoring System

> **Accuracy & Scope Notice:** This project is a Wokwi/software student proof-of-concept inspired by industrial printing machinery. It is **not** an official Nilpeter production system or a real industrial motor. Motor current is **simulated** using a potentiometer (`0–10 A`, not an ACS712 sensor), MPU6050 acceleration readings are simulated sensor readings (not verified industrial vibration measurements), and outputs do **not** claim predictive maintenance or confirmed motor fault detection.

## Mixed-Sensor Hardware Architecture (Wokwi / ESP32 DevKit V1)

1. **ESP32 DevKit V1**
2. **MPU6050 Accelerometer/Gyroscope (I2C: `SDA = GPIO21`, `SCL = GPIO22`)** — Reads 3-axis acceleration (`ax`, `ay`, `az` in `m/s²`) for vibration-related monitoring.
3. **DS18B20 Temperature Sensor (OneWire: `GPIO4`)** — Reads motor temperature (`°C`) directly via `OneWire` and `DallasTemperature`.
4. **Potentiometer (`GPIO34`)** — Used solely to simulate motor current (`0–10 A`).

## Key Features

- **Machine Overview:** Displays Machine ID (`M-01`), operating status, overall health/disconnection indicator, honest MQTT/simulation connection status, last update timestamp, and active mode (`Simulation` / `Connected`).
- **Live Sensor Cards:**
  - **3-Axis Acceleration (MPU6050):** Displays instantaneous `X`, `Y`, `Z` (`m/s²`), peak axis deviation, and **uncalibrated Windowed Dynamic RMS** (mean-subtracted 3D RMS over the last 10 valid samples).
  - **Temperature (DS18B20):** Displays `°C` or `Disconnected` if `-127.0 °C` / sensor fault is reported.
  - **Simulated Current (Potentiometer):** Displays `0–10 A` with clear labeling that it is potentiometer-simulated.
- **Configurable Illustrative Thresholds:**
  - Acceleration deviation: Warning `≥ 2.0 m/s²`, Critical `> 4.0 m/s²` (illustrative only; not a validated industrial vibration limit).
  - DS18B20 Temperature: Warning `≥ 60.0 °C`, Critical `> 80.0 °C`.
  - Simulated Current: Warning `≥ 7.0 A`, Critical `> 9.0 A`.
- **Safe Disconnection Handling:** Detects missing/disconnected MPU6050 or DS18B20 readings without crashing or triggering false threshold alarms.
- **Historical Analytics:** Plotly 3-axis acceleration chart, peak deviation, temperature, and simulated current charts, SQLite persistence, and CSV export.

## Quick Start (Windows 11)

```powershell
cd D:\ANTIGRAVITY\NILPETER
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m streamlit run app.py
```

See [ESP32_INTEGRATION.md](ESP32_INTEGRATION.md) for Wokwi wiring & MQTT setup, [PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md) for module details, [INSTALLATION.md](INSTALLATION.md) for environment setup, and [TESTING.md](TESTING.md) for test coverage.
