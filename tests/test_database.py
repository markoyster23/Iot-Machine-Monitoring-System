"""Tests for SQLite database storage and retrieval of mixed-sensor readings."""

import sqlite3

from src.alert_manager import AlertManager
from src.config import DEFAULT_THRESHOLDS
from src.database import DatabaseManager
from src.health_monitor import HealthMonitor
from src.models import SensorReading


def test_database_save_and_query(tmp_path):
    db = DatabaseManager(db_path=tmp_path / "test_monitor.db")
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    alert_mgr = AlertManager()

    r1 = SensorReading(
        machine_id="M-01", ax=0.1, ay=-0.1, az=9.81, temperature=48.0, current=5.0
    )
    rep1 = monitor.evaluate(r1)
    db.save_reading(r1, rep1)
    db.save_alerts(alert_mgr.generate_alerts(r1, rep1))

    r2 = SensorReading(
        machine_id="M-01", ax=4.4, ay=2.5, az=12.9, temperature=83.0, current=9.4
    )
    rep2 = monitor.evaluate(r2)
    db.save_reading(r2, rep2)
    db.save_alerts(alert_mgr.generate_alerts(r2, rep2))

    readings_df = db.get_readings(limit=10)
    alerts_df = db.get_alerts(limit=10)

    assert len(readings_df) == 2
    assert readings_df.iloc[-1]["overall_status"] == "Critical"
    assert readings_df.iloc[-1]["ax"] == 4.4
    assert len(alerts_df) == 4
    assert bool(alerts_df.iloc[0]["is_multi_fault"]) is True


def test_database_migrates_legacy_schema(tmp_path):
    db_path = tmp_path / "legacy.db"
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            "CREATE TABLE sensor_readings (id INTEGER PRIMARY KEY, vibration REAL)"
        )
    db = DatabaseManager(db_path=db_path)
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    r = SensorReading(
        machine_id="M-01", ax=0.2, ay=0.1, az=9.8, temperature=45.0, current=4.0
    )
    db.save_reading(r, monitor.evaluate(r))
    df = db.get_readings(limit=5)
    assert len(df) == 1
    assert "ax" in df.columns
