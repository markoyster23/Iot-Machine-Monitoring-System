"""Domain models for the NILPETER Smart IoT Motor Health Monitoring System."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional


class HealthStatus(str, Enum):
    """Condition status levels for individual sensors and overall machine health."""

    NORMAL = "Normal"
    WARNING = "Warning"
    CRITICAL = "Critical"
    DISCONNECTED = "Disconnected"

    @property
    def severity_rank(self) -> int:
        return {
            HealthStatus.NORMAL: 0,
            HealthStatus.WARNING: 1,
            HealthStatus.DISCONNECTED: 1,
            HealthStatus.CRITICAL: 2,
        }[self]


class MonitoringMode(str, Enum):
    """Operating mode of the monitoring dashboard."""

    SIMULATION = "Simulation"
    CONNECTED = "Connected"


class ConnectionState(str, Enum):
    """Honest connection state for MQTT / hardware telemetry."""

    DISCONNECTED = "Disconnected"
    CONNECTING = "Connecting"
    CONNECTED = "Connected"
    ERROR = "Error"


@dataclass(frozen=True)
class ThresholdRange:
    """Warning and critical upper thresholds for a single sensor metric."""

    warning_min: float
    critical_min: float
    unit: str
    min_valid: float
    max_valid: float

    def classify(self, value: Optional[float]) -> HealthStatus:
        """Classify a numeric reading into Normal, Warning, Critical, or Disconnected."""
        if value is None:
            return HealthStatus.DISCONNECTED
        if value > self.critical_min:
            return HealthStatus.CRITICAL
        if value >= self.warning_min:
            return HealthStatus.WARNING
        return HealthStatus.NORMAL


@dataclass
class SensorReading:
    """Validated motor telemetry reading for mixed-sensor ESP32 architecture."""

    machine_id: str
    ax: Optional[float]  # MPU6050 X-axis acceleration (m/s^2)
    ay: Optional[float]  # MPU6050 Y-axis acceleration (m/s^2)
    az: Optional[float]  # MPU6050 Z-axis acceleration (m/s^2)
    temperature: Optional[float]  # DS18B20 temperature (deg C)
    current: Optional[float]  # Potentiometer-simulated current (0-10 A)
    mpu6050_ok: bool = True
    ds18b20_ok: bool = True
    current_pot_ok: bool = True
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = "simulation"  # "simulation" or "mqtt"

    @property
    def accel_magnitude(self) -> Optional[float]:
        """Instantaneous 3-axis acceleration vector magnitude sqrt(ax^2 + ay^2 + az^2) in m/s^2."""
        if not self.mpu6050_ok or self.ax is None or self.ay is None or self.az is None:
            return None
        return round((self.ax ** 2 + self.ay ** 2 + self.az ** 2) ** 0.5, 3)

    @property
    def accel_dynamic_peak(self) -> Optional[float]:
        """
        Instantaneous peak axis deviation from static rest (0, 0, 9.81 m/s^2).
        Not a calibrated vibration RMS metric.
        """
        if not self.mpu6050_ok or self.ax is None or self.ay is None or self.az is None:
            return None
        return round(max(abs(self.ax), abs(self.ay), abs(self.az - 9.81)), 3)


@dataclass
class MachineHealthReport:
    """Evaluated health state across all motor parameters."""

    machine_id: str
    timestamp: datetime
    overall_status: HealthStatus
    operating_status: str
    acceleration_status: HealthStatus
    temperature_status: HealthStatus
    current_status: HealthStatus
    abnormal_parameters: List[str]
    disconnected_sensors: List[str]
    source: str


@dataclass
class AlertRecord:
    """Generated maintenance alert for an abnormal condition or sensor fault."""

    timestamp: datetime
    machine_id: str
    severity: HealthStatus
    affected_parameter: str
    title: str
    message: str
    recommended_action: str
    is_multi_fault: bool = False
    source: str = "simulation"
    current_value: str = ""
    threshold_info: str = ""
    why_it_matters: str = ""


@dataclass
class MaintenanceInsight:
    """Rule-based inspection suggestion (explicitly not a confirmed diagnosis or predictive maintenance)."""

    parameter: str
    severity: HealthStatus
    observation: str
    suggested_checks: List[str]
    disclaimer: str = (
        "Rule-based inspection suggestion from simulated threshold observation; "
        "not a confirmed mechanical fault diagnosis or predictive maintenance claim."
    )
