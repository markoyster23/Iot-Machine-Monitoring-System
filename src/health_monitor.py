"""Threshold-based machine health monitoring for mixed-sensor telemetry."""

from typing import Dict, List

from src.models import HealthStatus, MachineHealthReport, SensorReading, ThresholdRange


class HealthMonitor:
    """Evaluates mixed-sensor readings against configurable illustrative thresholds."""

    def __init__(self, thresholds: Dict[str, ThresholdRange]) -> None:
        self.thresholds = thresholds

    def evaluate(self, reading: SensorReading) -> MachineHealthReport:
        """Classify each sensor parameter and compute overall operating status."""
        accel_status = (
            self.thresholds["acceleration"].classify(reading.accel_dynamic_peak)
            if reading.mpu6050_ok
            else HealthStatus.DISCONNECTED
        )
        temp_status = (
            self.thresholds["temperature"].classify(reading.temperature)
            if reading.ds18b20_ok
            else HealthStatus.DISCONNECTED
        )
        curr_status = (
            self.thresholds["current"].classify(reading.current)
            if reading.current_pot_ok
            else HealthStatus.DISCONNECTED
        )

        abnormal: List[str] = []
        disconnected: List[str] = []

        for name, status in [
            ("Acceleration (MPU6050)", accel_status),
            ("Temperature (DS18B20)", temp_status),
            ("Simulated Current (Potentiometer)", curr_status),
        ]:
            if status in (HealthStatus.WARNING, HealthStatus.CRITICAL):
                abnormal.append(name)
            elif status == HealthStatus.DISCONNECTED:
                disconnected.append(name)

        statuses = [accel_status, temp_status, curr_status]
        overall_status = max(statuses, key=lambda s: s.severity_rank)

        if overall_status == HealthStatus.CRITICAL:
            operating_status = "Critical Threshold Exceeded"
        elif disconnected and not abnormal:
            operating_status = "Sensor Disconnection Detected"
        elif overall_status == HealthStatus.WARNING:
            operating_status = "Attention Required (Warning)"
        else:
            operating_status = "Running Normally (Simulated)"

        return MachineHealthReport(
            machine_id=reading.machine_id,
            timestamp=reading.timestamp,
            overall_status=overall_status,
            operating_status=operating_status,
            acceleration_status=accel_status,
            temperature_status=temp_status,
            current_status=curr_status,
            abnormal_parameters=abnormal,
            disconnected_sensors=disconnected,
            source=reading.source,
        )
