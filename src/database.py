"""SQLite persistence layer for mixed-sensor telemetry and alert history."""

import sqlite3
from pathlib import Path
from typing import List, Optional

import pandas as pd

from src.config import DEFAULT_DB_PATH
from src.models import AlertRecord, MachineHealthReport, SensorReading


class DatabaseManager:
    """Manages SQLite storage for MPU6050, DS18B20, simulated current, and alerts."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            # Check if legacy 3-potentiometer schema exists and migrate cleanly
            existing_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(sensor_readings)").fetchall()
            }
            if existing_cols and "ax" not in existing_cols:
                conn.execute("DROP TABLE sensor_readings")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sensor_readings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    machine_id TEXT NOT NULL,
                    ax REAL,
                    ay REAL,
                    az REAL,
                    accel_magnitude REAL,
                    accel_dynamic_peak REAL,
                    temperature REAL,
                    current REAL,
                    mpu6050_ok INTEGER NOT NULL,
                    ds18b20_ok INTEGER NOT NULL,
                    current_pot_ok INTEGER NOT NULL,
                    overall_status TEXT NOT NULL,
                    acceleration_status TEXT NOT NULL,
                    temperature_status TEXT NOT NULL,
                    current_status TEXT NOT NULL,
                    source TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    machine_id TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    affected_parameter TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    recommended_action TEXT NOT NULL,
                    is_multi_fault INTEGER NOT NULL,
                    source TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_readings_ts ON sensor_readings(timestamp DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_alerts_ts ON alerts(timestamp DESC)"
            )
            conn.commit()

    def save_reading(self, reading: SensorReading, report: MachineHealthReport) -> int:
        """Persist a validated mixed-sensor reading and its evaluated health statuses."""
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO sensor_readings (
                    timestamp, machine_id, ax, ay, az, accel_magnitude, accel_dynamic_peak,
                    temperature, current, mpu6050_ok, ds18b20_ok, current_pot_ok,
                    overall_status, acceleration_status, temperature_status, current_status, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    reading.timestamp.isoformat(),
                    reading.machine_id,
                    reading.ax,
                    reading.ay,
                    reading.az,
                    reading.accel_magnitude,
                    reading.accel_dynamic_peak,
                    reading.temperature,
                    reading.current,
                    1 if reading.mpu6050_ok else 0,
                    1 if reading.ds18b20_ok else 0,
                    1 if reading.current_pot_ok else 0,
                    report.overall_status.value,
                    report.acceleration_status.value,
                    report.temperature_status.value,
                    report.current_status.value,
                    reading.source,
                ),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def save_alerts(self, alerts: List[AlertRecord]) -> None:
        """Persist generated alerts."""
        if not alerts:
            return
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO alerts (
                    timestamp, machine_id, severity, affected_parameter,
                    title, message, recommended_action, is_multi_fault, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        a.timestamp.isoformat(),
                        a.machine_id,
                        a.severity.value,
                        a.affected_parameter,
                        a.title,
                        a.message,
                        a.recommended_action,
                        1 if a.is_multi_fault else 0,
                        a.source,
                    )
                    for a in alerts
                ],
            )
            conn.commit()

    def get_readings(
        self,
        limit: int = 200,
        machine_id: Optional[str] = None,
        source: Optional[str] = None,
    ) -> pd.DataFrame:
        """Fetch recent sensor readings as a Pandas DataFrame ordered chronologically."""
        query = "SELECT * FROM sensor_readings WHERE 1=1"
        params: list = []
        if machine_id:
            query += " AND machine_id = ?"
            params.append(machine_id)
        if source:
            query += " AND source = ?"
            params.append(source)
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._connect() as conn:
            df = pd.read_sql_query(query, conn, params=params)

        if not df.empty:
            df["timestamp"] = pd.to_datetime(df["timestamp"], format="ISO8601", utc=True)
            for flag_col in ("mpu6050_ok", "ds18b20_ok", "current_pot_ok"):
                df[flag_col] = df[flag_col].astype(bool)
            df = df.sort_values("timestamp").reset_index(drop=True)
        return df

    def get_alerts(self, limit: int = 100, machine_id: Optional[str] = None) -> pd.DataFrame:
        """Fetch recent alerts ordered newest first."""
        query = "SELECT * FROM alerts WHERE 1=1"
        params: list = []
        if machine_id:
            query += " AND machine_id = ?"
            params.append(machine_id)
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._connect() as conn:
            df = pd.read_sql_query(query, conn, params=params)

        if not df.empty:
            df["timestamp"] = pd.to_datetime(df["timestamp"], format="ISO8601", utc=True)
            df["is_multi_fault"] = df["is_multi_fault"].astype(bool)
        return df

    def clear_history(self) -> None:
        """Remove all stored readings and alerts."""
        with self._connect() as conn:
            conn.execute("DELETE FROM sensor_readings")
            conn.execute("DELETE FROM alerts")
            conn.commit()
