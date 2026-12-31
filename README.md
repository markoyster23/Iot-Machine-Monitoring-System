
# ⚙️ Smart IoT Motor Health Monitoring System

### Bringing machine condition monitoring to life with ESP32, MQTT and Python.

<p align="center">
  <strong>Monitor. Analyse. Detect. Understand.</strong>
</p>

A mixed-sensor IoT proof of concept demonstrating how machine operating conditions can be monitored through embedded hardware, real-time messaging and an interactive analytics dashboard.

The system combines an **ESP32-based sensor prototype**, **MQTT telemetry**, and a **Python-powered monitoring dashboard** to visualise acceleration, temperature and simulated current readings, track operating conditions, and generate rule-based alerts.

---

## 🚀 Project at a Glance

| Component | Implementation |
|---|---|
| Embedded Controller | ESP32 DevKit V1 |
| Acceleration Sensor | MPU6050 |
| Temperature Sensor | DS18B20 |
| Current Input | Potentiometer-based simulation |
| Communication | MQTT over TLS |
| Dashboard | Streamlit |
| Data Processing | Python |
| Database | SQLite |
| Visualisation | Plotly |
| Hardware Simulation | Wokwi |

**Project Domain:** Embedded Systems · Industrial IoT · Machine Condition Monitoring

---

## 🧠 Why This Project?

Machines continuously generate operating data. Changes in acceleration, temperature and electrical load can provide useful information about their operating conditions.

This project explores a simple question:

> What if machine operating data could be collected, transmitted and understood through one monitoring interface?

Instead of treating sensor readings as isolated numbers, the system brings them together into a unified dashboard where users can observe measurements, review historical trends and understand threshold-based alerts.

---

## 🏗️ System Architecture

The project follows a sensor-to-dashboard data pipeline:

```text
        SENSOR INPUTS
              |
     +--------+---------+
     |        |         |
   MPU6050  DS18B20  Potentiometer
     |        |         |
     +--------+---------+
              |
            ESP32
              |
        MQTT Telemetry
          over TLS
              |
       Python MQTT Client
              |
       Data Validation
              |
       Sensor Processing
              |
       +------+------+
       |             |
   SQLite DB     Alert Engine
       |             |
       +------+------+
              |
      Streamlit Dashboard
              |
     Monitoring & Analytics
```

### Hardware Architecture

| Component | ESP32 Connection | Purpose |
|---|---|---|
| MPU6050 | SDA: GPIO21, SCL: GPIO22 | Three-axis acceleration |
| DS18B20 | GPIO4 | Temperature measurement |
| Potentiometer | GPIO34 | Simulated current input |

The MPU6050 communicates over I2C, while the DS18B20 uses the OneWire protocol.

---

## ✨ Key Features

### 01 — Machine Overview

A centralised overview of the monitored machine, including:

- Machine identification (`M-01`).
- Overall machine health indication.
- Operating status.
- Data connection status.
- Last received update.
- Current monitoring mode.

### 02 — Live Sensor Monitoring

Three measurement channels are presented through dedicated dashboard cards.

**Acceleration — MPU6050**
- X, Y and Z acceleration readings in m/s².
- Peak axis deviation.
- Windowed dynamic RMS calculated from recent samples.
- Mean subtraction before RMS calculation.

**Temperature — DS18B20**
- Digital temperature readings in °C.
- Sensor disconnection handling.
- Temperature threshold monitoring.

**Current — Simulated Input**
- Potentiometer-controlled input.
- Illustrative 0–10 A display range.
- Current threshold monitoring.

### 03 — Rule-Based Alerts

The monitoring engine evaluates incoming readings against configurable warning and critical thresholds.

It can identify illustrative conditions such as:

- Elevated acceleration.
- High temperature.
- High simulated current.
- Multiple simultaneous threshold exceedances.
- Sensor disconnection or invalid readings.

The dashboard communicates these conditions through status indicators and inspection suggestions.

### 04 — Historical Analytics

Sensor readings are stored locally using SQLite.

The dashboard supports:

- Historical measurement records.
- Trend visualisation.
- Review of previous operating conditions.
- Sample-data loading for demonstrations.

### 05 — Configurable Thresholds

Warning and critical thresholds can be adjusted through the dashboard.

The system uses configurable demonstration limits rather than claiming universal industrial safety limits.

### 06 — MQTT Communication

The ESP32 publishes telemetry as JSON through MQTT.

The Python application subscribes to the configured topic, validates incoming messages and passes accepted readings into the monitoring pipeline.

---

## 📡 MQTT Telemetry

Example telemetry published by the ESP32:

```json
{
  "machine_id": "M-01",
  "ax": -0.49,
  "ay": 0.00,
  "az": 1.47,
  "temperature": 48.6,
  "current": 2.83,
  "sensors": {
    "mpu6050_ok": true,
    "ds18b20_ok": true,
    "current_pot_ok": true
  }
}
```

**Default MQTT Configuration**

| Setting | Value |
|---|---|
| Broker | broker.hivemq.com |
| Port | 8883 |
| Protocol | MQTT over TLS |
| Topic | `nilpeter/m01/motor/telemetry` |

The broker and topic can be configured through the dashboard settings.

---

## 🖥️ Dashboard

The Streamlit interface is organised around four main areas:

| Section | Function |
|---|---|
| Overview | Machine health and operating summary |
| Live Monitoring | Current sensor measurements and alerts |
| History | Previously recorded readings and trends |
| Settings | Monitoring configuration and MQTT connection settings |

The interface is designed to make sensor information accessible without requiring users to interpret raw serial output or JSON messages.

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| Embedded Hardware | ESP32 DevKit V1 |
| Firmware | Arduino C++ |
| Sensor Interfaces | I2C, OneWire, ADC |
| Hardware Simulation | Wokwi |
| Messaging | MQTT, Paho MQTT |
| Security | TLS |
| Backend | Python |
| Dashboard | Streamlit |
| Data Storage | SQLite |
| Charts | Plotly |
| Testing | Pytest |
| Version Control | Git, GitHub |

---

## ▶️ Getting Started

### Prerequisites

- Python 3.10 or later.
- Git.
- An MQTT broker accessible from your network.
- Wokwi for ESP32 hardware simulation.

### 1. Clone the Repository

```bash
git clone https://github.com/markoyster23/Iot-Machine-Monitoring-System.git

cd Iot-Machine-Monitoring-System
```

### 2. Create a Virtual Environment

**Windows PowerShell:**

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Launch the Dashboard

```bash
streamlit run app.py
```

Streamlit will display the local dashboard URL in the terminal.

### 5. Connect the ESP32 Prototype

1. Open the ESP32 project in Wokwi.
2. Start the simulation.
3. Configure the MQTT broker, port and topic.
4. Select the connected monitoring mode in the dashboard.
5. Connect to MQTT.
6. Observe incoming telemetry and dashboard updates.

---

## 🧪 Testing

The project includes automated tests covering core software modules, including:

- Sensor processing and validation.
- Alert management.
- Health monitoring.
- Database operations.
- MQTT message handling.
- Historical analytics.

Run the tests using:

```bash
python -m pytest tests/ -v
```

---

## ⚠️ Scope, Accuracy & Engineering Limitations

This is an educational proof of concept, not a validated industrial monitoring product.

To keep the demonstration technically accurate:

- **Current:** The 0–10 A value is generated using a potentiometer. An actual ACS712 current sensor is not connected.
- **Acceleration:** MPU6050 readings in the Wokwi prototype are simulated sensor outputs, not verified measurements of a physical motor's vibration.
- **Temperature:** DS18B20 provides a digital sensor reading in the prototype, but it is not measuring an actual motor.
- **RMS:** The displayed windowed dynamic RMS is an uncalibrated demonstration metric, not an industrial vibration severity measurement.
- **Alerts:** Threshold-based notifications are illustrative rules, not confirmed motor fault diagnoses.
- **Predictive Maintenance:** No validated fault dataset or predictive machine-learning model is implemented.

Real-world deployment would require physical sensor integration, electrical protection, sensor calibration, machine-specific thresholds, field testing and validation.

---

## 🔭 Future Improvements

Potential next development stages include:

- Integrating an actual current sensor with appropriate signal conditioning.
- Testing acceleration measurements on a physical motor.
- Adding calibrated vibration analysis and frequency-domain features.
- Implementing secure MQTT authentication and device-specific credentials.
- Adding remote access and cloud-based data storage.
- Developing validated anomaly detection using historical operating data.
- Testing the system under real machine operating conditions.

---

## 👨‍💻 Project Author

**Mark Oyster**

Electronics and Communication Engineering  
Embedded Systems | IoT | Python

This project represents an exploration of how embedded systems, sensor interfaces, communication protocols and software analytics can work together to make machine operating data easier to understand.

---

<p align="center">
  <strong>Built to explore the intersection of Embedded Systems, IoT and Industrial Monitoring.</strong>
</p>
