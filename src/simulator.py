"""Simulation engine for the mixed-sensor ESP32 architecture (MPU6050 + DS18B20 + Current Pot)."""

import random
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Dict

from src.config import DEFAULT_MACHINE_ID
from src.models import SensorReading


class SimulationScenario(str, Enum):
    """Predefined operating, fault, and disconnection simulation scenarios."""

    NORMAL = "Normal Operating"
    HIGH_ACCELERATION = "Elevated Acceleration"
    OVERHEATING = "Overheating (DS18B20)"
    HIGH_CURRENT = "High Simulated Current"
    MULTIPLE_FAULT = "Multiple-Fault"
    SENSOR_DISCONNECTED = "Sensor Disconnected"
    MANUAL = "Manual Control"


@dataclass(frozen=True)
class ScenarioBaseline:
    ax: float
    ay: float
    az: float
    temperature: float
    current: float
    accel_jitter: float = 0.25
    temp_jitter: float = 0.4
    curr_jitter: float = 0.15
    mpu6050_ok: bool = True
    ds18b20_ok: bool = True


SCENARIO_BASELINES: Dict[SimulationScenario, ScenarioBaseline] = {
    SimulationScenario.NORMAL: ScenarioBaseline(
        ax=0.15, ay=-0.10, az=9.81, temperature=44.5, current=4.5
    ),
    SimulationScenario.HIGH_ACCELERATION: ScenarioBaseline(
        ax=3.80, ay=2.90, az=12.40, temperature=51.0, current=5.4, accel_jitter=0.95
    ),
    SimulationScenario.OVERHEATING: ScenarioBaseline(
        ax=0.20, ay=-0.15, az=9.85, temperature=83.5, current=5.8, temp_jitter=1.1
    ),
    SimulationScenario.HIGH_CURRENT: ScenarioBaseline(
        ax=0.25, ay=0.18, az=9.90, temperature=55.0, current=9.4, curr_jitter=0.25
    ),
    SimulationScenario.MULTIPLE_FAULT: ScenarioBaseline(
        ax=4.20,
        ay=-3.60,
        az=13.50,
        temperature=85.5,
        current=9.6,
        accel_jitter=1.10,
        temp_jitter=1.2,
        curr_jitter=0.25,
    ),
    SimulationScenario.SENSOR_DISCONNECTED: ScenarioBaseline(
        ax=0.0,
        ay=0.0,
        az=0.0,
        temperature=0.0,
        current=4.2,
        mpu6050_ok=False,
        ds18b20_ok=False,
    ),
}


class MotorSimulator:
    """Generates simulated mixed-sensor ESP32 telemetry readings."""

    def __init__(self, machine_id: str = DEFAULT_MACHINE_ID) -> None:
        self.machine_id = machine_id

    def generate_reading(
        self,
        scenario: SimulationScenario,
        manual_ax: float = 0.15,
        manual_ay: float = -0.10,
        manual_az: float = 9.81,
        manual_temperature: float = 45.0,
        manual_current: float = 4.5,
        add_noise: bool = True,
    ) -> SensorReading:
        """Create a simulated SensorReading for the selected scenario or manual sliders."""
        if scenario == SimulationScenario.MANUAL:
            ax, ay, az = manual_ax, manual_ay, manual_az
            temp, curr = manual_temperature, manual_current
            if add_noise:
                ax += random.uniform(-0.08, 0.08)
                ay += random.uniform(-0.08, 0.08)
                az += random.uniform(-0.08, 0.08)
                temp += random.uniform(-0.2, 0.2)
                curr = min(10.0, max(0.0, curr + random.uniform(-0.05, 0.05)))
            return SensorReading(
                machine_id=self.machine_id,
                ax=round(ax, 3),
                ay=round(ay, 3),
                az=round(az, 3),
                temperature=round(temp, 2),
                current=round(curr, 3),
                mpu6050_ok=True,
                ds18b20_ok=True,
                current_pot_ok=True,
                timestamp=datetime.now(timezone.utc),
                source="simulation",
            )

        base = SCENARIO_BASELINES[scenario]
        if not base.mpu6050_ok or not base.ds18b20_ok:
            return SensorReading(
                machine_id=self.machine_id,
                ax=None if not base.mpu6050_ok else base.ax,
                ay=None if not base.mpu6050_ok else base.ay,
                az=None if not base.mpu6050_ok else base.az,
                temperature=None if not base.ds18b20_ok else base.temperature,
                current=round(base.current, 3),
                mpu6050_ok=base.mpu6050_ok,
                ds18b20_ok=base.ds18b20_ok,
                current_pot_ok=True,
                timestamp=datetime.now(timezone.utc),
                source="simulation",
            )

        if add_noise:
            ax = base.ax + random.uniform(-base.accel_jitter, base.accel_jitter)
            ay = base.ay + random.uniform(-base.accel_jitter, base.accel_jitter)
            az = base.az + random.uniform(-base.accel_jitter, base.accel_jitter)
            temp = base.temperature + random.uniform(-base.temp_jitter, base.temp_jitter)
            curr = min(10.0, max(0.0, base.current + random.uniform(-base.curr_jitter, base.curr_jitter)))
        else:
            ax, ay, az = base.ax, base.ay, base.az
            temp, curr = base.temperature, base.current

        return SensorReading(
            machine_id=self.machine_id,
            ax=round(ax, 3),
            ay=round(ay, 3),
            az=round(az, 3),
            temperature=round(temp, 2),
            current=round(curr, 3),
            mpu6050_ok=True,
            ds18b20_ok=True,
            current_pot_ok=True,
            timestamp=datetime.now(timezone.utc),
            source="simulation",
        )
