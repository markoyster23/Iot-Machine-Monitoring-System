"""Tests for alert generation, multi-fault detection, and disconnection alerts."""

from src.alert_manager import AlertManager
from src.config import DEFAULT_THRESHOLDS
from src.health_monitor import HealthMonitor
from src.models import HealthStatus, SensorReading


def test_no_alerts_when_normal():
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    mgr = AlertManager()
    reading = SensorReading(
        machine_id="M-01", ax=0.1, ay=-0.1, az=9.81, temperature=45.0, current=4.0
    )
    report = monitor.evaluate(reading)
    assert mgr.generate_alerts(reading, report) == []
    assert mgr.generate_maintenance_insights(reading, report) == []


def test_sensor_disconnection_alerts():
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    mgr = AlertManager()
    reading = SensorReading(
        machine_id="M-01",
        ax=None,
        ay=None,
        az=None,
        temperature=None,
        current=4.0,
        mpu6050_ok=False,
        ds18b20_ok=False,
    )
    report = monitor.evaluate(reading)
    alerts = mgr.generate_alerts(reading, report)
    assert len(alerts) == 2
    assert all(a.severity == HealthStatus.DISCONNECTED for a in alerts)


def test_multiple_simultaneous_abnormalities():
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    mgr = AlertManager()
    reading = SensorReading(
        machine_id="M-01", ax=4.5, ay=-3.2, az=13.5, temperature=84.0, current=9.5
    )
    report = monitor.evaluate(reading)
    alerts = mgr.generate_alerts(reading, report)
    assert len(alerts) == 4
    assert alerts[0].title == "Multiple Issues Detected at Once"
    assert alerts[0].is_multi_fault is True

    insights = mgr.generate_maintenance_insights(reading, report)
    assert len(insights) == 3
    assert all("not a confirmed mechanical fault diagnosis" in i.disclaimer for i in insights)


def test_operator_friendly_alert_fields_populated():
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    mgr = AlertManager(DEFAULT_THRESHOLDS)
    reading = SensorReading(
        machine_id="M-01", ax=0.1, ay=0.0, az=9.81, temperature=82.5, current=4.5
    )
    report = monitor.evaluate(reading)
    alerts = mgr.generate_alerts(reading, report)
    assert len(alerts) == 1
    assert alerts[0].current_value == "82.5 °C"
    assert "60.0 °C" in alerts[0].threshold_info
    assert "80.0 °C" in alerts[0].threshold_info
    assert len(alerts[0].why_it_matters) > 10
