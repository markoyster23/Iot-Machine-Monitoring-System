"""Sensor data validation, parsing, and disconnection handling for mixed-sensor telemetry."""

import math
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from src.config import DEFAULT_MACHINE_ID, DEFAULT_THRESHOLDS
from src.models import SensorReading, ThresholdRange

DS18B20_DISCONNECTED_VALUE = -127.0


class SensorValidationError(ValueError):
    """Raised when incoming sensor data is malformed, non-numeric, or out of range."""


class SensorProcessor:
    """Validates and normalizes mixed-sensor payloads (MPU6050, DS18B20, Current Pot)."""

    ACCEL_FIELDS = ("ax", "ay", "az")

    def __init__(self, thresholds: Optional[Dict[str, ThresholdRange]] = None) -> None:
        self.thresholds = thresholds or DEFAULT_THRESHOLDS

    def parse_payload(
        self,
        payload: Dict[str, Any],
        source: str = "mqtt",
        default_machine_id: str = DEFAULT_MACHINE_ID,
    ) -> SensorReading:
        """
        Validate a dictionary payload and return a normalized SensorReading.

        Supports partial sensor disconnection via `sensors` status flags or `null` values
        for disconnected MPU6050 / DS18B20 sensors, while rejecting completely malformed payloads.
        """
        if not isinstance(payload, dict):
            raise SensorValidationError("Payload must be a JSON object/dictionary.")

        machine_id = str(payload.get("machine_id") or default_machine_id).strip()
        if not machine_id:
            raise SensorValidationError("machine_id must not be empty.")

        sensor_flags = payload.get("sensors") if isinstance(payload.get("sensors"), dict) else {}

        # 1. MPU6050 3-axis acceleration (ax, ay, az)
        mpu_flag = sensor_flags.get("mpu6050_ok")
        has_all_axes = all(f in payload for f in self.ACCEL_FIELDS)
        if mpu_flag is False or (has_all_axes and any(payload.get(f) is None for f in self.ACCEL_FIELDS)):
            mpu6050_ok = False
            ax = ay = az = None
        else:
            if not has_all_axes:
                missing_axes = [f for f in self.ACCEL_FIELDS if f not in payload]
                raise SensorValidationError(
                    f"Missing required MPU6050 acceleration field(s): {', '.join(missing_axes)}"
                )
            accel_limits = self.thresholds["acceleration"]
            ax = self._validate_numeric(payload["ax"], "ax", accel_limits)
            ay = self._validate_numeric(payload["ay"], "ay", accel_limits)
            az = self._validate_numeric(payload["az"], "az", accel_limits)
            mpu6050_ok = True

        # 2. DS18B20 temperature
        if "temperature" not in payload:
            raise SensorValidationError("Missing required sensor field: temperature")
        ds_flag = sensor_flags.get("ds18b20_ok")
        raw_temp = payload["temperature"]
        if ds_flag is False or raw_temp is None:
            ds18b20_ok = False
            temperature = None
        else:
            temp_val = self._validate_numeric(raw_temp, "temperature", self.thresholds["temperature"])
            if abs(temp_val - DS18B20_DISCONNECTED_VALUE) < 0.01:
                ds18b20_ok = False
                temperature = None
            else:
                ds18b20_ok = True
                temperature = temp_val

        # 3. Potentiometer-simulated current (0-10 A)
        if "current" not in payload:
            raise SensorValidationError("Missing required sensor field: current")
        pot_flag = sensor_flags.get("current_pot_ok")
        raw_curr = payload["current"]
        if pot_flag is False or raw_curr is None:
            current_pot_ok = False
            current = None
        else:
            current_pot_ok = True
            current = self._validate_numeric(raw_curr, "current", self.thresholds["current"])

        timestamp = self._parse_timestamp(payload.get("timestamp"))
        return SensorReading(
            machine_id=machine_id,
            ax=ax,
            ay=ay,
            az=az,
            temperature=temperature,
            current=current,
            mpu6050_ok=mpu6050_ok,
            ds18b20_ok=ds18b20_ok,
            current_pot_ok=current_pot_ok,
            timestamp=timestamp,
            source=source,
        )

    @staticmethod
    def _validate_numeric(raw_val: Any, field_name: str, limits: ThresholdRange) -> float:
        if isinstance(raw_val, bool):
            raise SensorValidationError(f"Sensor field '{field_name}' must be numeric, got boolean.")
        try:
            num_val = float(raw_val)
        except (TypeError, ValueError) as exc:
            raise SensorValidationError(
                f"Sensor field '{field_name}' must be numeric, got {raw_val!r}."
            ) from exc

        if math.isnan(num_val) or math.isinf(num_val):
            raise SensorValidationError(f"Sensor field '{field_name}' cannot be NaN or Inf.")

        # Allow DS18B20 disconnected sentinel (-127.0) to be caught by caller
        if field_name == "temperature" and abs(num_val - DS18B20_DISCONNECTED_VALUE) < 0.01:
            return DS18B20_DISCONNECTED_VALUE

        if num_val < limits.min_valid or num_val > limits.max_valid:
            raise SensorValidationError(
                f"Sensor field '{field_name}' ({num_val} {limits.unit}) is outside valid bounds "
                f"[{limits.min_valid}, {limits.max_valid}]."
            )
        return round(num_val, 3)

    @staticmethod
    def _parse_timestamp(raw_ts: Any) -> datetime:
        if raw_ts is None:
            return datetime.now(timezone.utc)
        if isinstance(raw_ts, datetime):
            return raw_ts if raw_ts.tzinfo else raw_ts.replace(tzinfo=timezone.utc)
        if isinstance(raw_ts, (int, float)):
            return datetime.fromtimestamp(float(raw_ts), tz=timezone.utc)
        if isinstance(raw_ts, str):
            text = raw_ts.strip()
            if text.endswith("Z"):
                text = text[:-1] + "+00:00"
            try:
                dt = datetime.fromisoformat(text)
                return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            except ValueError as exc:
                raise SensorValidationError(f"Invalid timestamp format: {raw_ts!r}") from exc
        raise SensorValidationError(f"Unsupported timestamp type: {type(raw_ts).__name__}")
