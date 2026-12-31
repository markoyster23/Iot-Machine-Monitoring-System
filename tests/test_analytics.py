"""Tests for historical analytics calculations and windowed dynamic acceleration RMS."""

import json
from pathlib import Path

from src.analytics import compute_historical_summary, compute_windowed_accel_rms
from src.config import DEFAULT_THRESHOLDS
from src.database import DatabaseManager
from src.health_monitor import HealthMonitor
from src.sensor_processor import SensorProcessor


def test_historical_summary_with_sample_data(tmp_path):
    sample_path = Path(__file__).resolve().parent.parent / "sample_data" / "sample_readings.json"
    raw_items = json.loads(sample_path.read_text(encoding="utf-8"))

    db = DatabaseManager(db_path=tmp_path / "analytics.db")
    processor = SensorProcessor(DEFAULT_THRESHOLDS)
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)

    for item in raw_items:
        reading = processor.parse_payload(item, source="simulation")
        report = monitor.evaluate(reading)
        db.save_reading(reading, report)

    df = db.get_readings(limit=50)
    summary = compute_historical_summary(df)

    assert summary.total_readings == len(raw_items)
    assert summary.abnormal_readings > 0
    assert summary.windowed_accel_rms is not None
    assert summary.windowed_accel_rms > 0
    assert summary.rms_sample_count == len(raw_items)
    assert summary.temperature is not None
    assert summary.temperature.maximum == 84.8
    assert summary.current is not None
    assert summary.current.maximum == 9.65


def test_windowed_rms_requires_at_least_two_samples(tmp_path):
    db = DatabaseManager(db_path=tmp_path / "single.db")
    processor = SensorProcessor(DEFAULT_THRESHOLDS)
    monitor = HealthMonitor(DEFAULT_THRESHOLDS)
    reading = processor.parse_payload(
        {"machine_id": "M-01", "ax": 0.1, "ay": 0.0, "az": 9.81, "temperature": 45.0, "current": 4.0}
    )
    db.save_reading(reading, monitor.evaluate(reading))
    df = db.get_readings(limit=10)
    rms, count = compute_windowed_accel_rms(df, window_size=10)
    assert rms is None
    assert count == 1
