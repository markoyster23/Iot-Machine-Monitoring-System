"""Configuration management for thresholds, MQTT, database, and simulation."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict

from src.models import ThresholdRange

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "nilpeter_monitor.db"
DEFAULT_CONFIG_PATH = DATA_DIR / "thresholds_config.json"

DEFAULT_MACHINE_ID = "M-01"
DEFAULT_RMS_WINDOW_SIZE = 10

# Illustrative demonstration thresholds (NOT validated industrial specifications)
DEFAULT_THRESHOLDS: Dict[str, ThresholdRange] = {
    "acceleration": ThresholdRange(
        warning_min=2.0,
        critical_min=4.0,
        unit="m/s²",
        min_valid=-40.0,
        max_valid=40.0,
    ),
    "temperature": ThresholdRange(
        warning_min=60.0,
        critical_min=80.0,
        unit="°C",
        min_valid=-55.0,
        max_valid=125.0,
    ),
    "current": ThresholdRange(
        warning_min=7.0,
        critical_min=9.0,
        unit="A",
        min_valid=0.0,
        max_valid=10.0,
    ),
}


@dataclass
class MQTTConfig:
    """MQTT broker and topic settings for ESP32 telemetry."""

    broker_host: str = "broker.hivemq.com"
    broker_port: int = 8883
    topic: str = "nilpeter/m01/motor/telemetry"
    client_id: str = "nilpeter-dashboard-m01"
    keepalive: int = 60


class ConfigManager:
    """Manages configurable illustrative thresholds with optional JSON persistence."""

    def __init__(self, config_path: Path = DEFAULT_CONFIG_PATH) -> None:
        self.config_path = Path(config_path)
        self.thresholds: Dict[str, ThresholdRange] = {
            k: ThresholdRange(**asdict(v)) for k, v in DEFAULT_THRESHOLDS.items()
        }
        self.load()

    def load(self) -> Dict[str, ThresholdRange]:
        """Load thresholds from JSON if present; otherwise keep defaults."""
        if not self.config_path.exists():
            return self.thresholds
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
            for key, default_range in DEFAULT_THRESHOLDS.items():
                if key in raw and isinstance(raw[key], dict):
                    w_min = float(raw[key].get("warning_min", default_range.warning_min))
                    c_min = float(raw[key].get("critical_min", default_range.critical_min))
                    if w_min < c_min:
                        self.thresholds[key] = ThresholdRange(
                            warning_min=w_min,
                            critical_min=c_min,
                            unit=default_range.unit,
                            min_valid=default_range.min_valid,
                            max_valid=default_range.max_valid,
                        )
        except (ValueError, TypeError, OSError):
            self.reset_defaults()
        return self.thresholds

    def save(self) -> None:
        """Persist current thresholds to disk."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {k: asdict(v) for k, v in self.thresholds.items()}
        self.config_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def update_threshold(self, parameter: str, warning_min: float, critical_min: float) -> None:
        """Update warning and critical thresholds for a parameter after validation."""
        if parameter not in self.thresholds:
            raise ValueError(f"Unknown parameter: {parameter}")
        current = self.thresholds[parameter]
        if warning_min < 0 or critical_min > current.max_valid:
            raise ValueError(
                f"Thresholds for {parameter} must stay within "
                f"[0, {current.max_valid}] {current.unit}."
            )
        if warning_min >= critical_min:
            raise ValueError(
                f"Warning threshold ({warning_min}) must be strictly less than "
                f"critical threshold ({critical_min})."
            )
        self.thresholds[parameter] = ThresholdRange(
            warning_min=float(warning_min),
            critical_min=float(critical_min),
            unit=current.unit,
            min_valid=current.min_valid,
            max_valid=current.max_valid,
        )
        self.save()

    def reset_defaults(self) -> Dict[str, ThresholdRange]:
        """Restore initial illustrative demonstration thresholds."""
        self.thresholds = {
            k: ThresholdRange(**asdict(v)) for k, v in DEFAULT_THRESHOLDS.items()
        }
        if self.config_path.exists():
            self.save()
        return self.thresholds
