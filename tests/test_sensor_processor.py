"""Tests for mixed-sensor payload processing, disconnection handling, and validation."""

import pytest

from src.sensor_processor import SensorProcessor, SensorValidationError


def test_parse_valid_mixed_sensor_payload():
    processor = SensorProcessor()
    reading = processor.parse_payload(
        {
            "machine_id": "M-01",
            "ax": 0.15,
            "ay": -0.10,
            "az": 9.81,
            "temperature": 48.5,
            "current": 5.2,
            "sensors": {"mpu6050_ok": True, "ds18b20_ok": True, "current_pot_ok": True},
        },
        source="mqtt",
    )
    assert reading.machine_id == "M-01"
    assert reading.ax == 0.15
    assert reading.ay == -0.10
    assert reading.az == 9.81
    assert reading.temperature == 48.5
    assert reading.current == 5.2
    assert reading.mpu6050_ok is True
    assert reading.ds18b20_ok is True
    assert reading.source == "mqtt"


def test_ds18b20_disconnected_sentinel_handled_safely():
    processor = SensorProcessor()
    reading = processor.parse_payload(
        {
            "machine_id": "M-01",
            "ax": 0.1,
            "ay": 0.0,
            "az": 9.81,
            "temperature": -127.0,
            "current": 4.0,
        }
    )
    assert reading.ds18b20_ok is False
    assert reading.temperature is None
    assert reading.mpu6050_ok is True


def test_mpu6050_disconnected_flag_handled_safely():
    processor = SensorProcessor()
    reading = processor.parse_payload(
        {
            "machine_id": "M-01",
            "ax": None,
            "ay": None,
            "az": None,
            "temperature": 45.0,
            "current": 4.0,
            "sensors": {"mpu6050_ok": False, "ds18b20_ok": True, "current_pot_ok": True},
        }
    )
    assert reading.mpu6050_ok is False
    assert reading.ax is None
    assert reading.accel_magnitude is None
    assert reading.accel_dynamic_peak is None


def test_missing_accel_axis_raises():
    processor = SensorProcessor()
    with pytest.raises(SensorValidationError, match="Missing required MPU6050"):
        processor.parse_payload(
            {"machine_id": "M-01", "ax": 0.1, "ay": 0.2, "temperature": 45.0, "current": 4.0}
        )


def test_non_numeric_sensor_field_raises():
    processor = SensorProcessor()
    with pytest.raises(SensorValidationError, match="must be numeric"):
        processor.parse_payload(
            {"machine_id": "M-01", "ax": "bad", "ay": 0.0, "az": 9.8, "temperature": 45.0, "current": 4.0}
        )


def test_boolean_sensor_field_raises():
    processor = SensorProcessor()
    with pytest.raises(SensorValidationError, match="boolean"):
        processor.parse_payload(
            {"machine_id": "M-01", "ax": 0.0, "ay": 0.0, "az": 9.8, "temperature": True, "current": 4.0}
        )


def test_current_above_10a_raises():
    processor = SensorProcessor()
    with pytest.raises(SensorValidationError, match="outside valid bounds"):
        processor.parse_payload(
            {"machine_id": "M-01", "ax": 0.0, "ay": 0.0, "az": 9.8, "temperature": 45.0, "current": 11.5}
        )


def test_nan_sensor_field_raises():
    processor = SensorProcessor()
    with pytest.raises(SensorValidationError, match="NaN or Inf"):
        processor.parse_payload(
            {
                "machine_id": "M-01",
                "ax": float("nan"),
                "ay": 0.0,
                "az": 9.8,
                "temperature": 45.0,
                "current": 4.0,
            }
        )
