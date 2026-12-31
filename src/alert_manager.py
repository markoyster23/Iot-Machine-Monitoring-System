"""Alert generation and rule-based inspection suggestions in operator-friendly language."""

from typing import Dict, List, Optional, Tuple

from src.config import DEFAULT_THRESHOLDS
from src.models import (
    AlertRecord,
    HealthStatus,
    MachineHealthReport,
    MaintenanceInsight,
    SensorReading,
    ThresholdRange,
)


class AlertManager:
    """Generates plain-language alerts and inspection suggestions from threshold evaluations."""

    _PARAMETER_GUIDANCE: Dict[str, Tuple[str, str, str, List[str]]] = {
        "Acceleration (MPU6050)": (
            "Unusual Motion / Acceleration",
            "Inspect mounting bolts, shaft alignment, and MPU6050 sensor seating.",
            "Excessive mechanical motion can accelerate bearing wear and loosen machine fasteners.",
            [
                "Inspect motor base mounting bolts and frame rigidity.",
                "Check shaft and coupling alignment on the test rig.",
                "Note: Readings come from a simulated MPU6050 and are not verified industrial vibration measurements.",
            ],
        ),
        "Temperature (DS18B20)": (
            "High Motor Temperature",
            "Check cooling fan airflow, vents, and bearing lubrication.",
            "Sustained overheating can degrade motor winding insulation and dry out bearing grease.",
            [
                "Inspect cooling fan, air vents, and heat-dissipation surfaces for blockage.",
                "Check bearing lubrication levels and lubricant condition.",
                "Verify DS18B20 sensor placement and thermal contact.",
            ],
        ),
        "Simulated Current (Potentiometer)": (
            "High Simulated Electrical Current",
            "Check the GPIO34 load simulation dial and verify mechanical drag on a real setup.",
            "High electrical current indicates the motor is working harder than normal, risking overheating.",
            [
                "Verify the GPIO34 potentiometer position (simulates 0–10 A load, not an ACS712 sensor).",
                "In a real setup, inspect driven load and mechanical transmission for excess resistance.",
                "Check supply voltage balance and electrical connections.",
            ],
        ),
    }

    def __init__(self, thresholds: Optional[Dict[str, ThresholdRange]] = None) -> None:
        self.thresholds = thresholds or DEFAULT_THRESHOLDS

    def generate_alerts(
        self, reading: SensorReading, report: MachineHealthReport
    ) -> List[AlertRecord]:
        """Create plain-language alerts with current value, threshold, impact, and action."""
        alerts: List[AlertRecord] = []

        # 1. Sensor disconnection alerts
        for sensor_name in report.disconnected_sensors:
            alerts.append(
                AlertRecord(
                    timestamp=reading.timestamp,
                    machine_id=reading.machine_id,
                    severity=HealthStatus.DISCONNECTED,
                    affected_parameter=sensor_name,
                    title=f"Sensor Disconnected: {sensor_name}",
                    message=(
                        f"The {sensor_name} stopped sending valid readings, so this measurement "
                        "cannot be monitored right now."
                    ),
                    recommended_action=(
                        "Check the sensor cable and pins (MPU6050: GPIO21/22, "
                        "DS18B20: GPIO4 with 4.7k pull-up, Potentiometer: GPIO34)."
                    ),
                    is_multi_fault=False,
                    source=reading.source,
                    current_value="No signal / Disconnected",
                    threshold_info="Valid signal required",
                    why_it_matters="Without a live sensor signal, abnormal heat or motion on this channel will go unnoticed.",
                )
            )

        # 2. Threshold exceedance alerts
        accel_peak = reading.accel_dynamic_peak
        acc_t = self.thresholds["acceleration"]
        temp_t = self.thresholds["temperature"]
        curr_t = self.thresholds["current"]

        param_map = [
            (
                "Acceleration (MPU6050)",
                report.acceleration_status,
                f"{accel_peak:.2f} m/s² (peak deviation)" if accel_peak is not None else "N/A",
                f"Warning ≥ {acc_t.warning_min} m/s² • Critical > {acc_t.critical_min} m/s² (illustrative)",
            ),
            (
                "Temperature (DS18B20)",
                report.temperature_status,
                f"{reading.temperature:.1f} °C" if reading.temperature is not None else "N/A",
                f"Warning ≥ {temp_t.warning_min} °C • Critical > {temp_t.critical_min} °C",
            ),
            (
                "Simulated Current (Potentiometer)",
                report.current_status,
                f"{reading.current:.2f} A (simulated)" if reading.current is not None else "N/A",
                f"Warning ≥ {curr_t.warning_min} A • Critical > {curr_t.critical_min} A",
            ),
        ]

        for param_name, status, formatted_val, thresh_str in param_map:
            if status not in (HealthStatus.WARNING, HealthStatus.CRITICAL):
                continue
            title_prefix, action, why_matters, _ = self._PARAMETER_GUIDANCE[param_name]
            level_word = "critical" if status == HealthStatus.CRITICAL else "warning"
            alerts.append(
                AlertRecord(
                    timestamp=reading.timestamp,
                    machine_id=reading.machine_id,
                    severity=status,
                    affected_parameter=param_name,
                    title=f"{title_prefix} ({status.value})",
                    message=(
                        f"{param_name} reached {formatted_val}, which is above the {level_word} limit."
                    ),
                    recommended_action=action,
                    is_multi_fault=len(report.abnormal_parameters) > 1,
                    source=reading.source,
                    current_value=formatted_val,
                    threshold_info=thresh_str,
                    why_it_matters=why_matters,
                )
            )

        # 3. Multiple simultaneous abnormalities summary
        if len(report.abnormal_parameters) > 1:
            joined = ", ".join(report.abnormal_parameters)
            alerts.insert(
                0,
                AlertRecord(
                    timestamp=reading.timestamp,
                    machine_id=reading.machine_id,
                    severity=report.overall_status,
                    affected_parameter=joined,
                    title="Multiple Issues Detected at Once",
                    message=(
                        f"More than one sensor is above normal limits at the same time: {joined}."
                    ),
                    recommended_action=(
                        "Inspect mechanical load, alignment, and cooling together before continuing operation."
                    ),
                    is_multi_fault=True,
                    source=reading.source,
                    current_value=f"{len(report.abnormal_parameters)} channels above limit",
                    threshold_info="Multiple simultaneous exceedances",
                    why_it_matters="Combined stress across multiple parameters increases the risk of rapid equipment wear.",
                ),
            )

        return alerts

    def generate_maintenance_insights(
        self, reading: SensorReading, report: MachineHealthReport
    ) -> List[MaintenanceInsight]:
        """Provide rule-based inspection suggestions without claiming confirmed fault diagnosis."""
        insights: List[MaintenanceInsight] = []

        accel_peak = reading.accel_dynamic_peak
        param_details = [
            (
                "Acceleration (MPU6050)",
                report.acceleration_status,
                f"{accel_peak:.2f} m/s² peak axis deviation" if accel_peak is not None else "N/A",
            ),
            (
                "Temperature (DS18B20)",
                report.temperature_status,
                f"{reading.temperature:.1f} °C" if reading.temperature is not None else "N/A",
            ),
            (
                "Simulated Current (Potentiometer)",
                report.current_status,
                f"{reading.current:.2f} A (potentiometer)" if reading.current is not None else "N/A",
            ),
        ]

        for param_name, status, formatted_val in param_details:
            if status not in (HealthStatus.WARNING, HealthStatus.CRITICAL):
                continue
            _, _, _, checks = self._PARAMETER_GUIDANCE[param_name]
            insights.append(
                MaintenanceInsight(
                    parameter=param_name,
                    severity=status,
                    observation=(
                        f"Observed {param_name.lower()} of {formatted_val} "
                        f"({status.value} illustrative threshold range)."
                    ),
                    suggested_checks=checks,
                )
            )

        return insights
