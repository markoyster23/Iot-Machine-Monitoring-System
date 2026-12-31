"""Historical analytics and windowed dynamic acceleration RMS computation."""

from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
import pandas as pd

from src.config import DEFAULT_RMS_WINDOW_SIZE


@dataclass(frozen=True)
class MetricSummary:
    """Summary statistics (min, max, average, latest) for a numeric parameter."""

    minimum: float
    maximum: float
    average: float
    latest: float


@dataclass(frozen=True)
class HistoricalSummary:
    """Aggregated telemetry statistics across the selected history."""

    total_readings: int
    abnormal_readings: int
    accel_dynamic_peak: Optional[MetricSummary]
    temperature: Optional[MetricSummary]
    current: Optional[MetricSummary]
    windowed_accel_rms: Optional[float]
    rms_sample_count: int


def compute_windowed_accel_rms(
    df: pd.DataFrame, window_size: int = DEFAULT_RMS_WINDOW_SIZE
) -> Tuple[Optional[float], int]:
    """
    Compute uncalibrated windowed dynamic acceleration RMS (m/s^2) from MPU6050 samples.

    Method:
      1. Select the most recent `window_size` valid MPU6050 rows (non-null ax, ay, az).
      2. Subtract the per-axis window mean to remove static gravity/DC bias.
      3. Compute RMS across the 3D dynamic vector:
         sqrt(mean((ax - mx)^2 + (ay - my)^2 + (az - mz)^2)).

    Requires at least 2 valid samples in the window; returns (None, count) otherwise.
    """
    if df is None or df.empty:
        return None, 0

    valid = df.dropna(subset=["ax", "ay", "az"])
    if "mpu6050_ok" in valid.columns:
        valid = valid[valid["mpu6050_ok"] == True]  # noqa: E712

    window = valid.tail(window_size)
    count = len(window)
    if count < 2:
        return None, count

    dx = window["ax"].astype(float).to_numpy() - float(window["ax"].astype(float).mean())
    dy = window["ay"].astype(float).to_numpy() - float(window["ay"].astype(float).mean())
    dz = window["az"].astype(float).to_numpy() - float(window["az"].astype(float).mean())

    rms = float(np.sqrt(np.mean(dx ** 2 + dy ** 2 + dz ** 2)))
    return round(rms, 3), count


def compute_historical_summary(
    df: pd.DataFrame, rms_window_size: int = DEFAULT_RMS_WINDOW_SIZE
) -> HistoricalSummary:
    """Compute min, max, average, latest, abnormality counts, and windowed RMS."""
    if df is None or df.empty:
        return HistoricalSummary(
            total_readings=0,
            abnormal_readings=0,
            accel_dynamic_peak=None,
            temperature=None,
            current=None,
            windowed_accel_rms=None,
            rms_sample_count=0,
        )

    abnormal_count = int(df["overall_status"].isin(["Warning", "Critical"]).sum())

    def summarize(col: str) -> Optional[MetricSummary]:
        if col not in df.columns:
            return None
        series = df[col].dropna().astype(float)
        if series.empty:
            return None
        return MetricSummary(
            minimum=round(float(series.min()), 2),
            maximum=round(float(series.max()), 2),
            average=round(float(series.mean()), 2),
            latest=round(float(series.iloc[-1]), 2),
        )

    rms_val, rms_count = compute_windowed_accel_rms(df, window_size=rms_window_size)

    return HistoricalSummary(
        total_readings=len(df),
        abnormal_readings=abnormal_count,
        accel_dynamic_peak=summarize("accel_dynamic_peak"),
        temperature=summarize("temperature"),
        current=summarize("current"),
        windowed_accel_rms=rms_val,
        rms_sample_count=rms_count,
    )
