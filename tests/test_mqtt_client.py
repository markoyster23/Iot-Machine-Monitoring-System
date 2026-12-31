"""Tests for MQTT payload validation and connection state integrity."""

from src.models import ConnectionState
from src.mqtt_client import MQTTTelemetryClient


def test_valid_mqtt_json_payload():
    client = MQTTTelemetryClient()
    payload = (
        b'{"machine_id": "M-01", "ax": 0.25, "ay": -0.15, "az": 9.85, '
        b'"temperature": 65.0, "current": 7.4, '
        b'"sensors": {"mpu6050_ok": true, "ds18b20_ok": true, "current_pot_ok": true}}'
    )
    reading = client.handle_raw_message(payload)
    assert reading is not None
    assert reading.machine_id == "M-01"
    assert reading.ax == 0.25
    assert reading.temperature == 65.0
    assert reading.current == 7.4
    assert reading.source == "mqtt"

    drained = client.drain_readings()
    assert len(drained) == 1
    assert client.drain_readings() == []


def test_invalid_mqtt_json_payload_rejected():
    client = MQTTTelemetryClient()
    assert client.handle_raw_message(b"not-json") is None
    assert client.last_error is not None
    assert client.drain_readings() == []


def test_missing_fields_mqtt_payload_rejected():
    client = MQTTTelemetryClient()
    assert client.handle_raw_message(b'{"machine_id": "M-01", "ax": 0.2}') is None
    assert "Missing required MPU6050" in (client.last_error or "")


def test_initial_connection_state_is_disconnected():
    client = MQTTTelemetryClient()
    assert client.state == ConnectionState.DISCONNECTED
