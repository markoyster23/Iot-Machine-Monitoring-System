# Testing Guide

## Automated Test Suite

The `tests/` directory uses `pytest` to verify:
- **Sensor data processing** (`tests/test_sensor_processor.py`): valid parsing, missing fields, `None`, booleans, non-numeric strings, `NaN`, and out-of-bounds values.
- **Threshold classification** (`tests/test_health_monitor.py`): Normal, Warning, Critical boundaries, and custom threshold updates.
- **Alert & multi-fault logic** (`tests/test_alert_manager.py`): single faults, multiple simultaneous abnormalities, and non-diagnostic disclaimers on maintenance insights.
- **SQLite storage** (`tests/test_database.py`): saving and querying `sensor_readings` and `alerts`.
- **MQTT payload validation** (`tests/test_mqtt_client.py`): valid JSON ingestion, malformed JSON rejection, missing fields, and initial disconnected state.
- **Historical analytics** (`tests/test_analytics.py`): Pandas min/max/average aggregation against `sample_data/sample_readings.json`.

## Running Tests (Windows 11)

```powershell
cd D:\ANTIGRAVITY\NILPETER
.\.venv\Scripts\python.exe -m pytest -v
```
