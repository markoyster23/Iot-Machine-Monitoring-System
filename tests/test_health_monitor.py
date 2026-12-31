"""Tests for threshold classification and mixed-sensor health monitoring."""

from src.config import DEFAULT_THRESHOLDS, ConfigManager
from src.health_monitor import HealthMonitor
from src.models import HealthStatus, SensorReading


def test_normal_classification():
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    reading = SensorReading(
        machine_id="M-01", ax=0.1, ay=-0.1, az=9.81, temperature=50.0, current=5.5
    )
    report = monitor.evaluate(reading)
    assert report.overall_status == HealthStatus.NORMAL
    assert report.abnormal_parameters == []
    assert report.disconnected_sensors == []


def test_warning_classification_boundaries():
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    reading = SensorReading(
        machine_id="M-01", ax=2.0, ay=0.0, az=9.81, temperature=60.0, current=7.0
    )
    report = monitor.evaluate(reading)
    assert report.acceleration_status == HealthStatus.WARNING
    assert report.temperature_status == HealthStatus.WARNING
    assert report.current_status == HealthStatus.WARNING
    assert report.overall_status == HealthStatus.WARNING


def test_critical_classification():
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    reading = SensorReading(
        machine_id="M-01", ax=4.5, ay=0.2, az=9.81, temperature=55.0, current=5.0
    )
    report = monitor.evaluate(reading)
    assert report.acceleration_status == HealthStatus.CRITICAL
    assert report.temperature_status == HealthStatus.NORMAL
    assert report.overall_status == HealthStatus.CRITICAL
    assert report.abnormal_parameters == ["Acceleration (MPU6050)"]


def test_disconnected_sensor_status():
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    reading = SensorReading(
        machine_id="M-01",
        ax=None,
        ay=None,
        az=None,
        temperature=None,
        current=4.2,
        mpu6050_ok=False,
        ds18b20_ok=False,
    )
    report = monitor.evaluate(reading)
    assert report.acceleration_status == HealthStatus.DISCONNECTED
    assert report.temperature_status == HealthStatus.DISCONNECTED
    assert report.current_status == HealthStatus.NORMAL
    assert report.overall_status == HealthStatus.DISCONNECTED
    assert len(report.disconnected_sensors) == 2


def test_configurable_thresholds(tmp_path):
    cfg = ConfigManager(config_path=tmp_path / "thresholds.json")
    cfg.update_threshold("acceleration", warning_min=1.0, critical_min=2.0)
    monitor = HealthMonitor(cfg.thresholds)
    reading = SensorReading(
        machine_id="M-01", ax=2.5, ay=0.0, az=9.81, temperature=45.0, current=4.0
    )
    report = monitor.evaluate(reading)
    assert report.acceleration_status == HealthStatus.CRITICAL
