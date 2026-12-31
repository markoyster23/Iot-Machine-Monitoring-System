# Project Architecture

## System Overview

The platform separates mixed-sensor telemetry ingestion, validation, threshold evaluation, SQLite persistence, Pandas analytics, and the Streamlit SCADA dashboard.

```
[ESP32 DevKit V1 / Wokwi]
  ├── MPU6050 (I2C GPIO21/22: ax, ay, az)
  ├── DS18B20 (OneWire GPIO4: temperature)
  └── Potentiometer (GPIO34: 0-10A current)
        │
        ▼  (MQTT JSON: nilpeter/m01/motor/telemetry)
  [mqtt_client.py] ──▶ [sensor_processor.py] ──▶ [health_monitor.py]
                                                        │
[simulator.py] ─────────────────────────────────────────┤
                                                        ▼
[app.py (Streamlit)] ◀── [analytics.py] ◀── [database.py] ◀── [alert_manager.py]
```

## Windowed Dynamic Acceleration RMS Method

Instantaneous acceleration readings are **not** labeled as calibrated vibration RMS. When sufficient samples exist (`>= 2` valid MPU6050 readings in a window of `N = 10` samples), `src/analytics.py` computes an **uncalibrated Windowed Dynamic RMS**:
1. Take the last `N` valid MPU6050 samples (`ax`, `ay`, `az`).
2. Subtract the per-axis window mean `(ax - mean(ax), ay - mean(ay), az - mean(az))` to remove static gravity/DC bias.
3. Compute `sqrt(mean(dx² + dy² + dz²))` in `m/s²`.

## Illustrative Thresholds (Not Industrial Specifications)

| Channel | Normal | Warning | Critical |
| --- | --- | --- | --- |
| Acceleration Peak Deviation (`m/s²`) | `< 2.0` | `2.0 – 4.0` | `> 4.0` |
| DS18B20 Temperature (`°C`) | `< 60.0` | `60.0 – 80.0` | `> 80.0` |
| Simulated Current (`A`, Potentiometer) | `< 7.0` | `7.0 – 9.0` | `> 9.0` |
