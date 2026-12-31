"""NILPETER | Smart Motor Health Monitoring Dashboard (Operator-Focused SCADA Redesign)."""

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.alert_manager import AlertManager
from src.analytics import compute_historical_summary, compute_windowed_accel_rms
from src.config import (
    DEFAULT_MACHINE_ID,
    DEFAULT_RMS_WINDOW_SIZE,
    ConfigManager,
    MQTTConfig,
)
from src.database import DatabaseManager
from src.health_monitor import HealthMonitor
from src.models import (
    ConnectionState,
    HealthStatus,
    MachineHealthReport,
    MonitoringMode,
    SensorReading,
)
from src.mqtt_client import MQTTTelemetryClient
from src.sensor_processor import SensorProcessor
from src.simulator import MotorSimulator, SimulationScenario

st.set_page_config(
    page_title="NILPETER | Smart Motor Health Monitoring",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Operator-friendly labels mapped from internal HealthStatus
OPERATOR_HEALTH_LABELS = {
    HealthStatus.NORMAL: ("Healthy", "✅", "#10B981", "rgba(16, 185, 129, 0.14)"),
    HealthStatus.WARNING: ("Needs Attention", "⚠️", "#F59E0B", "rgba(245, 158, 11, 0.16)"),
    HealthStatus.CRITICAL: ("Critical", "🚨", "#EF4444", "rgba(239, 68, 68, 0.18)"),
    HealthStatus.DISCONNECTED: ("Sensor Disconnected", "🔌", "#94A3B8", "rgba(148, 163, 184, 0.16)"),
}


def inject_industrial_css() -> None:
    """Apply clean dark navy industrial styling with strong contrast."""
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #0B1120;
            color: #F1F5F9;
        }
        .top-banner {
            background: #111827;
            border: 1px solid #1E293B;
            border-left: 5px solid #00B4D8;
            border-radius: 10px;
            padding: 14px 20px;
            margin-bottom: 14px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
        }
        .brand-title {
            font-size: 1.35rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            color: #F8FAFC;
        }
        .brand-sub {
            font-size: 0.82rem;
            color: #94A3B8;
            margin-top: 2px;
        }
        .mode-pill {
            padding: 6px 14px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.05em;
            text-transform: uppercase;
        }
        .pill-sim {
            background: rgba(245, 158, 11, 0.16);
            color: #FBBF24;
            border: 1px solid #F59E0B;
        }
        .pill-live {
            background: rgba(16, 185, 129, 0.16);
            color: #34D399;
            border: 1px solid #10B981;
        }
        .pill-offline {
            background: rgba(239, 68, 68, 0.16);
            color: #F87171;
            border: 1px solid #EF4444;
        }
        .hero-health {
            border-radius: 12px;
            padding: 24px 28px;
            margin-bottom: 16px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 16px;
        }
        .hero-status-text {
            font-size: 2.2rem;
            font-weight: 800;
            letter-spacing: 0.02em;
            line-height: 1.1;
        }
        .hero-machine-meta {
            font-size: 0.92rem;
            color: #CBD5E1;
            margin-top: 6px;
        }
        .info-tile {
            background-color: #111827;
            border: 1px solid #1E293B;
            border-radius: 10px;
            padding: 14px 16px;
            height: 100%;
        }
        .tile-label {
            font-size: 0.74rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94A3B8;
            margin-bottom: 4px;
        }
        .tile-val {
            font-size: 1.05rem;
            font-weight: 600;
            color: #F8FAFC;
        }
        .sensor-card {
            background-color: #111827;
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 18px 20px;
            margin-bottom: 8px;
        }
        .sensor-title {
            font-size: 0.95rem;
            font-weight: 700;
            color: #E2E8F0;
        }
        .sensor-explain {
            font-size: 0.80rem;
            color: #94A3B8;
            margin-top: 4px;
        }
        .sensor-reading {
            font-size: 2.25rem;
            font-weight: 800;
            color: #F8FAFC;
            margin: 12px 0 8px 0;
            font-variant-numeric: tabular-nums;
        }
        .sensor-thresh {
            font-size: 0.78rem;
            color: #94A3B8;
            margin-top: 8px;
        }
        .badge-inline {
            display: inline-block;
            padding: 3px 11px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        .op-alert-card {
            background-color: #111827;
            border: 1px solid #1E293B;
            border-radius: 10px;
            padding: 16px 18px;
            margin-bottom: 12px;
        }
        .op-alert-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 10px;
            margin: 10px 0;
            padding: 10px 12px;
            background-color: #0B1120;
            border-radius: 8px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state() -> None:
    """Initialize backend services and UI state cleanly."""
    if "config_manager" not in st.session_state:
        st.session_state.config_manager = ConfigManager()
    if "db" not in st.session_state:
        st.session_state.db = DatabaseManager()
    if "machine_id" not in st.session_state:
        st.session_state.machine_id = DEFAULT_MACHINE_ID
    if "simulator" not in st.session_state:
        st.session_state.simulator = MotorSimulator(machine_id=st.session_state.machine_id)
    if "mqtt_config" not in st.session_state:
        st.session_state.mqtt_config = MQTTConfig()
    if "mqtt_client" not in st.session_state:
        processor = SensorProcessor(st.session_state.config_manager.thresholds)
        st.session_state.mqtt_client = MQTTTelemetryClient(
            config=st.session_state.mqtt_config,
            processor=processor,
        )
    if "monitoring_mode" not in st.session_state:
        st.session_state.monitoring_mode = MonitoringMode.SIMULATION
    if "sim_scenario" not in st.session_state:
        st.session_state.sim_scenario = SimulationScenario.NORMAL.value
    if "sim_ax" not in st.session_state:
        st.session_state.sim_ax = 0.15
    if "sim_ay" not in st.session_state:
        st.session_state.sim_ay = -0.10
    if "sim_az" not in st.session_state:
        st.session_state.sim_az = 9.81
    if "sim_temp" not in st.session_state:
        st.session_state.sim_temp = 45.0
    if "sim_curr" not in st.session_state:
        st.session_state.sim_curr = 4.5
    if "auto_stream" not in st.session_state:
        st.session_state.auto_stream = True
    if "poll_interval" not in st.session_state:
        st.session_state.poll_interval = 2.5
    if "latest_reading" not in st.session_state:
        st.session_state.latest_reading = None
    if "latest_report" not in st.session_state:
        st.session_state.latest_report = None
    if "latest_alerts" not in st.session_state:
        st.session_state.latest_alerts = []


def process_and_store_reading(reading: SensorReading) -> None:
    """Evaluate thresholds, generate operator alerts, and store in SQLite."""
    thresholds = st.session_state.config_manager.thresholds
    monitor = HealthMonitor(thresholds)
    alert_mgr = AlertManager(thresholds)

    report = monitor.evaluate(reading)
    alerts = alert_mgr.generate_alerts(reading, report)

    st.session_state.db.save_reading(reading, report)
    st.session_state.db.save_alerts(alerts)

    st.session_state.latest_reading = reading
    st.session_state.latest_report = report
    st.session_state.latest_alerts = alerts


def update_telemetry_tick() -> None:
    """Fetch new telemetry from either Simulation or live MQTT stream."""
    if st.session_state.monitoring_mode == MonitoringMode.SIMULATION:
        if st.session_state.auto_stream or st.session_state.latest_reading is None:
            st.session_state.simulator.machine_id = st.session_state.machine_id
            reading = st.session_state.simulator.generate_reading(
                scenario=SimulationScenario(st.session_state.sim_scenario),
                manual_ax=st.session_state.sim_ax,
                manual_ay=st.session_state.sim_ay,
                manual_az=st.session_state.sim_az,
                manual_temperature=st.session_state.sim_temp,
                manual_current=st.session_state.sim_curr,
            )
            process_and_store_reading(reading)
    else:
        incoming = st.session_state.mqtt_client.drain_readings()
        for r in incoming:
            process_and_store_reading(r)


def seed_sample_history() -> None:
    """Load sample readings from sample_data/sample_readings.json into SQLite."""
    sample_path = Path(__file__).resolve().parent / "sample_data" / "sample_readings.json"
    if not sample_path.exists():
        return
    raw_list = json.loads(sample_path.read_text(encoding="utf-8"))
    processor = SensorProcessor(st.session_state.config_manager.thresholds)
    for item in raw_list:
        reading = processor.parse_payload(item, source=item.get("source", "simulation"))
        process_and_store_reading(reading)


def render_top_banner() -> None:
    """Render clean top header with unmistakable Simulation vs Live Hardware indicator."""
    mode = st.session_state.monitoring_mode
    mqtt_state = st.session_state.mqtt_client.state

    if mode == MonitoringMode.SIMULATION:
        pill = '<span class="mode-pill pill-sim">SIMULATION MODE &bull; NOT LIVE HARDWARE</span>'
    elif mqtt_state == ConnectionState.CONNECTED:
        pill = '<span class="mode-pill pill-live">LIVE HARDWARE / WOKWI CONNECTED</span>'
    else:
        pill = f'<span class="mode-pill pill-offline">LIVE HARDWARE &bull; {mqtt_state.value.upper()}</span>'

    st.markdown(
        f"""
        <div class="top-banner">
            <div>
                <div class="brand-title">NILPETER | SMART MOTOR HEALTH MONITORING</div>
                <div class="brand-sub">
                    Proof-of-Concept Operator Dashboard &bull; Simulated &amp; Mixed-Sensor Prototype
                </div>
            </div>
            <div>{pill}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_compact_sidebar() -> None:
    """Keep sidebar minimal: quick simulation scenario switcher & live stream toggle."""
    st.sidebar.markdown("### Quick Controls")
    if st.session_state.monitoring_mode == MonitoringMode.SIMULATION:
        st.sidebar.caption("Currently running in **Simulation Mode**.")
        st.session_state.sim_scenario = st.sidebar.selectbox(
            "Test Scenario",
            options=[s.value for s in SimulationScenario],
            index=[s.value for s in SimulationScenario].index(st.session_state.sim_scenario),
            help="Switch between normal operation and simulated abnormal conditions.",
        )
        if st.session_state.sim_scenario == SimulationScenario.MANUAL.value:
            st.session_state.sim_temp = st.sidebar.slider("Temperature (°C)", 20.0, 120.0, st.session_state.sim_temp, 0.5)
            st.session_state.sim_curr = st.sidebar.slider("Simulated Current (A)", 0.0, 10.0, st.session_state.sim_curr, 0.1)
            st.session_state.sim_ax = st.sidebar.slider("X-Axis Accel (m/s²)", -15.0, 15.0, st.session_state.sim_ax, 0.1)
            st.session_state.sim_ay = st.sidebar.slider("Y-Axis Accel (m/s²)", -15.0, 15.0, st.session_state.sim_ay, 0.1)
            st.session_state.sim_az = st.sidebar.slider("Z-Axis Accel (m/s²)", -5.0, 20.0, st.session_state.sim_az, 0.1)

        st.session_state.auto_stream = st.sidebar.toggle(
            "Auto-Update Readings",
            value=st.session_state.auto_stream,
            help="Automatically generate simulated readings at the configured polling interval.",
        )
        if st.sidebar.button("Sample Reading Now", use_container_width=True):
            reading = st.session_state.simulator.generate_reading(
                scenario=SimulationScenario(st.session_state.sim_scenario),
                manual_ax=st.session_state.sim_ax,
                manual_ay=st.session_state.sim_ay,
                manual_az=st.session_state.sim_az,
                manual_temperature=st.session_state.sim_temp,
                manual_current=st.session_state.sim_curr,
            )
            process_and_store_reading(reading)
    else:
        mqtt_state = st.session_state.mqtt_client.state
        st.sidebar.caption(f"Currently in **Connected Mode** ({mqtt_state.value}).")
        if st.session_state.mqtt_client.last_error:
            st.sidebar.error(st.session_state.mqtt_client.last_error)
        st.session_state.auto_stream = st.sidebar.toggle(
            "Auto-Poll MQTT Stream",
            value=st.session_state.auto_stream,
        )
        st.sidebar.info("Configure broker, topic, and thresholds in the **Settings** tab.")


def render_overview_page(
    reading: Optional[SensorReading], report: Optional[MachineHealthReport]
) -> None:
    """5-second-readable Overview page for factory operators and managers."""
    mode = st.session_state.monitoring_mode
    mqtt_state = st.session_state.mqtt_client.state

    if report:
        op_label, icon, color, bg = OPERATOR_HEALTH_LABELS[report.overall_status]
        op_status = report.operating_status
    else:
        op_label, icon, color, bg = ("Awaiting Data", "⏳", "#94A3B8", "rgba(148,163,184,0.14)")
        op_status = "Waiting for first sensor reading"

    if mode == MonitoringMode.SIMULATION:
        conn_display = "Simulation Active (No Hardware)"
        source_display = "Simulation"
    elif mqtt_state == ConnectionState.CONNECTED:
        conn_display = f"Connected ({st.session_state.mqtt_config.broker_host})"
        source_display = "Live Hardware / Wokwi (MQTT)"
    else:
        conn_display = f"MQTT {mqtt_state.value}"
        source_display = "Live Hardware (Disconnected)"

    last_updated = (
        reading.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC") if reading else "No data received yet"
    )

    st.markdown(
        f"""
        <div class="hero-health" style="background:{bg}; border: 2px solid {color};">
            <div>
                <div style="font-size:0.80rem; text-transform:uppercase; letter-spacing:0.08em; color:#CBD5E1;">
                    Overall Machine Health
                </div>
                <div class="hero-status-text" style="color:{color};">
                    {icon} {op_label}
                </div>
                <div class="hero-machine-meta">
                    <strong>Machine:</strong> Drive Motor Prototype &bull;
                    <strong>Machine ID:</strong> {st.session_state.machine_id}
                </div>
            </div>
            <div style="text-align:right;">
                <div style="font-size:0.82rem; color:#CBD5E1;">Current Operating Status</div>
                <div style="font-size:1.15rem; font-weight:700; color:#F8FAFC;">{op_status}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if mode == MonitoringMode.CONNECTED and mqtt_state != ConnectionState.CONNECTED:
        err_msg = st.session_state.mqtt_client.last_error or "Not connected to MQTT broker."
        st.error(f"**Hardware Connection Issue:** {err_msg} Open **Settings** to connect or switch to Simulation Mode.")

    c1, c2, c3, c4 = st.columns(4)
    tiles = [
        ("Machine ID", st.session_state.machine_id),
        ("Data Connection Status", conn_display),
        ("Last Updated", last_updated),
        ("Data Source Mode", source_display),
    ]
    for col, (lbl, val) in zip([c1, c2, c3, c4], tiles):
        col.markdown(
            f"""
            <div class="info-tile">
                <div class="tile-label">{lbl}</div>
                <div class="tile-val">{val}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("")
    st.markdown("### Current Attention Summary")
    alerts = st.session_state.latest_alerts
    if not reading or not report:
        st.info("No sensor readings have arrived yet. Enable Auto-Update or connect your ESP32 in **Settings**.")
    elif not alerts:
        st.success(
            "Everything looks normal. All connected channels are within their illustrative operating ranges."
        )
    else:
        for alert in alerts[:3]:
            a_label, a_icon, a_color, _ = OPERATOR_HEALTH_LABELS[alert.severity]
            st.warning(
                f"{a_icon} **{alert.title}** — {alert.message} **Suggested check:** {alert.recommended_action}"
            )

    st.caption(
        "**Accuracy Note:** This is a Wokwi/software student proof-of-concept, not an actual Nilpeter "
        "production motor. Current is simulated using a potentiometer (not an ACS712), MPU6050 values are "
        "simulated sensor data, and alerts do not claim predictive maintenance or confirmed fault diagnosis."
    )


def render_live_monitoring_page(
    reading: Optional[SensorReading],
    report: Optional[MachineHealthReport],
    history_df: pd.DataFrame,
) -> None:
    """Simple 3-card Live Monitoring view + operator-friendly Alerts & Recommendations."""
    thresholds = st.session_state.config_manager.thresholds

    st.markdown("### Live Sensor Readings")
    c1, c2, c3 = st.columns(3)

    # A. Vibration / Acceleration Card
    with c1:
        st_status = report.acceleration_status if report else HealthStatus.NORMAL
        lbl, icon, color, bg = (
            OPERATOR_HEALTH_LABELS[st_status]
            if report
            else ("Awaiting Data", "⏳", "#94A3B8", "rgba(148,163,184,0.14)")
        )
        acc_t = thresholds["acceleration"]

        if reading and reading.mpu6050_ok and reading.accel_dynamic_peak is not None:
            main_val = f"{reading.accel_dynamic_peak:.2f} m/s²"
        elif reading and not reading.mpu6050_ok:
            main_val = "Disconnected"
        else:
            main_val = "-- m/s²"

        rms_val, rms_n = compute_windowed_accel_rms(history_df, DEFAULT_RMS_WINDOW_SIZE)
        rms_note = (
            f"{rms_val:.2f} m/s² ({rms_n}-sample windowed RMS, uncalibrated)"
            if rms_val is not None
            else f"Collecting window ({rms_n}/{DEFAULT_RMS_WINDOW_SIZE} samples)"
        )

        st.markdown(
            f"""
            <div class="sensor-card">
                <div class="sensor-title">Vibration / Motion (Simulated MPU6050)</div>
                <div class="sensor-explain">
                    Measures sudden movement deviation from rest. Uncalibrated simulation metric—not a validated industrial vibration limit.
                </div>
                <div class="sensor-reading">{main_val}</div>
                <span class="badge-inline" style="color:{color}; background:{bg}; border:1px solid {color};">
                    {icon} {lbl}
                </span>
                <div class="sensor-thresh">
                    Illustrative limit: Warning ≥ {acc_t.warning_min} m/s² &bull; Critical > {acc_t.critical_min} m/s²<br/>
                    Windowed Dynamic RMS: <strong>{rms_note}</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.expander("Technical Details (3-Axis MPU6050 X / Y / Z)"):
            if reading and reading.mpu6050_ok and reading.ax is not None:
                a1, a2, a3 = st.columns(3)
                a1.metric("X-Axis", f"{reading.ax:+.2f} m/s²")
                a2.metric("Y-Axis", f"{reading.ay:+.2f} m/s²")
                a3.metric("Z-Axis", f"{reading.az:+.2f} m/s²")
                st.caption(
                    "Windowed Dynamic RMS subtracts the per-axis window mean to remove gravity (~9.81 m/s² on Z) "
                    "across the last 10 valid MPU6050 samples."
                )
            else:
                st.info("MPU6050 3-axis values are unavailable (awaiting data or sensor disconnected).")

    # B. Temperature Card
    with c2:
        st_status = report.temperature_status if report else HealthStatus.NORMAL
        lbl, icon, color, bg = (
            OPERATOR_HEALTH_LABELS[st_status]
            if report
            else ("Awaiting Data", "⏳", "#94A3B8", "rgba(148,163,184,0.14)")
        )
        temp_t = thresholds["temperature"]

        if reading and reading.ds18b20_ok and reading.temperature is not None:
            temp_val = f"{reading.temperature:.1f} °C"
        elif reading and not reading.ds18b20_ok:
            temp_val = "Disconnected"
        else:
            temp_val = "-- °C"

        st.markdown(
            f"""
            <div class="sensor-card">
                <div class="sensor-title">Temperature (DS18B20 Sensor)</div>
                <div class="sensor-explain">
                    Monitors motor housing heat to help spot cooling or lubrication issues early.
                </div>
                <div class="sensor-reading">{temp_val}</div>
                <span class="badge-inline" style="color:{color}; background:{bg}; border:1px solid {color};">
                    {icon} {lbl}
                </span>
                <div class="sensor-thresh">
                    Threshold: Warning ≥ {temp_t.warning_min} °C &bull; Critical > {temp_t.critical_min} °C
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # C. Electrical Current Card
    with c3:
        st_status = report.current_status if report else HealthStatus.NORMAL
        lbl, icon, color, bg = (
            OPERATOR_HEALTH_LABELS[st_status]
            if report
            else ("Awaiting Data", "⏳", "#94A3B8", "rgba(148,163,184,0.14)")
        )
        curr_t = thresholds["current"]

        if reading and reading.current_pot_ok and reading.current is not None:
            curr_val = f"{reading.current:.2f} A"
        elif reading and not reading.current_pot_ok:
            curr_val = "Disconnected"
        else:
            curr_val = "-- A"

        st.markdown(
            f"""
            <div class="sensor-card">
                <div class="sensor-title">Electrical Current (Potentiometer-Simulated)</div>
                <div class="sensor-explain">
                    <strong>Simulated 0–10 A signal</strong> from the GPIO34 dial—not an actual motor current (ACS712) measurement.
                </div>
                <div class="sensor-reading">{curr_val}</div>
                <span class="badge-inline" style="color:{color}; background:{bg}; border:1px solid {color};">
                    {icon} {lbl}
                </span>
                <div class="sensor-thresh">
                    Threshold: Warning ≥ {curr_t.warning_min} A &bull; Critical > {curr_t.critical_min} A
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.markdown("### Alerts and Recommendations")
    alerts = st.session_state.latest_alerts
    if not reading or not report:
        st.info("No active alerts. Waiting for sensor readings.")
    elif not alerts:
        st.success("All monitored parameters are normal. No operator action required.")
    else:
        for alert in alerts:
            a_lbl, a_icon, a_color, _ = OPERATOR_HEALTH_LABELS[alert.severity]
            st.markdown(
                f"""
                <div class="op-alert-card" style="border-left: 5px solid {a_color};">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                        <strong style="font-size:1.02rem; color:{a_color};">{a_icon} {alert.title}</strong>
                        <span style="font-size:0.78rem; color:#94A3B8;">{alert.timestamp.strftime("%H:%M:%S UTC")}</span>
                    </div>
                    <div style="margin-top:8px; color:#E2E8F0; font-size:0.90rem;">
                        <strong>What happened:</strong> {alert.message}
                    </div>
                    <div class="op-alert-grid">
                        <div>
                            <div class="tile-label">Affected Parameter</div>
                            <div style="font-size:0.88rem; font-weight:600;">{alert.affected_parameter}</div>
                        </div>
                        <div>
                            <div class="tile-label">Current Value</div>
                            <div style="font-size:0.88rem; font-weight:600;">{alert.current_value or 'See reading'}</div>
                        </div>
                        <div>
                            <div class="tile-label">Applicable Threshold</div>
                            <div style="font-size:0.88rem; font-weight:600;">{alert.threshold_info or a_lbl}</div>
                        </div>
                    </div>
                    <div style="font-size:0.88rem; color:#CBD5E1; margin-top:4px;">
                        <strong>Why it matters:</strong> {alert.why_it_matters or 'Indicates operation outside normal demonstration limits.'}
                    </div>
                    <div style="font-size:0.88rem; color:#38BDF8; margin-top:6px;">
                        <strong>Suggested Inspection Action:</strong> {alert.recommended_action}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def _filter_by_time_range(df: pd.DataFrame, range_label: str) -> pd.DataFrame:
    if df.empty or range_label == "All Stored Data":
        return df
    deltas = {
        "Last 15 Minutes": timedelta(minutes=15),
        "Last 1 Hour": timedelta(hours=1),
        "Last 24 Hours": timedelta(hours=24),
    }
    cutoff = datetime.now(timezone.utc) - deltas[range_label]
    return df[df["timestamp"] >= cutoff]


def _build_trend_chart(
    df: pd.DataFrame,
    column: str,
    title: str,
    unit: str,
    warning_min: float,
    critical_min: float,
    color: str,
) -> go.Figure:
    fig = go.Figure()
    valid = df.dropna(subset=[column]) if not df.empty and column in df.columns else pd.DataFrame()
    if not valid.empty:
        fig.add_trace(
            go.Scatter(
                x=valid["timestamp"],
                y=valid[column],
                mode="lines+markers",
                name=title,
                line=dict(color=color, width=2.2),
                marker=dict(size=4),
                hovertemplate=f"%{{y:.2f}} {unit}<br>%{{x}}<extra></extra>",
            )
        )
        fig.add_hline(y=warning_min, line_dash="dash", line_color="#F59E0B", annotation_text=f"Warning ({warning_min} {unit})")
        fig.add_hline(y=critical_min, line_dash="dash", line_color="#EF4444", annotation_text=f"Critical ({critical_min} {unit})")

    fig.update_layout(
        title=dict(text=f"{title} ({unit})", font=dict(size=14, color="#F1F5F9")),
        height=280,
        margin=dict(l=16, r=16, t=42, b=24),
        paper_bgcolor="#111827",
        plot_bgcolor="#0B1120",
        font=dict(color="#CBD5E1"),
        xaxis=dict(gridcolor="#1E293B", title="Time (UTC)"),
        yaxis=dict(gridcolor="#1E293B", title=unit),
        showlegend=False,
    )
    return fig


def render_history_page(history_df: pd.DataFrame, alerts_df: pd.DataFrame) -> None:
    """Dedicated Historical Analytics page with time-range filter, trends, and CSV export."""
    st.markdown("### Historical Trends & Alert Log")
    if history_df.empty:
        st.info("No historical data stored yet. Use Simulation Mode or load sample data in **Settings**.")
        return

    time_range = st.selectbox(
        "Time Range",
        options=["Last 15 Minutes", "Last 1 Hour", "Last 24 Hours", "All Stored Data"],
        index=3,
    )
    filtered_df = _filter_by_time_range(history_df, time_range)
    filtered_alerts = _filter_by_time_range(alerts_df, time_range) if not alerts_df.empty else alerts_df

    if filtered_df.empty:
        st.warning(f"No readings found in '{time_range}'. Try selecting 'All Stored Data'.")
        return

    summary = compute_historical_summary(filtered_df, DEFAULT_RMS_WINDOW_SIZE)
    thresholds = st.session_state.config_manager.thresholds

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Readings in Range", summary.total_readings)
    m2.metric("Abnormal Events", summary.abnormal_readings)
    m3.metric(
        "Windowed Dynamic RMS",
        f"{summary.windowed_accel_rms:.2f} m/s²" if summary.windowed_accel_rms is not None else "N/A",
        help="Uncalibrated mean-subtracted 3D RMS over the last 10 valid MPU6050 samples.",
    )
    m4.metric(
        "Avg Temp / Current",
        f"{summary.temperature.average if summary.temperature else '--'} °C / "
        f"{summary.current.average if summary.current else '--'} A",
    )

    st.plotly_chart(
        _build_trend_chart(
            filtered_df,
            "accel_dynamic_peak",
            "Acceleration / Vibration Trend (Simulated MPU6050 Peak Deviation)",
            "m/s²",
            thresholds["acceleration"].warning_min,
            thresholds["acceleration"].critical_min,
            "#00B4D8",
        ),
        use_container_width=True,
    )

    c_temp, c_curr = st.columns(2)
    with c_temp:
        st.plotly_chart(
            _build_trend_chart(
                filtered_df,
                "temperature",
                "Temperature Trend (DS18B20)",
                "°C",
                thresholds["temperature"].warning_min,
                thresholds["temperature"].critical_min,
                "#F97316",
            ),
            use_container_width=True,
        )
    with c_curr:
        st.plotly_chart(
            _build_trend_chart(
                filtered_df,
                "current",
                "Simulated Current Trend (GPIO34 Potentiometer)",
                "A",
                thresholds["current"].warning_min,
                thresholds["current"].critical_min,
                "#A855F7",
            ),
            use_container_width=True,
        )

    with st.expander("View 3-Axis Raw Acceleration Trend (X, Y, Z in m/s²)"):
        fig_3d = go.Figure()
        valid_3d = filtered_df.dropna(subset=["ax", "ay", "az"])
        for col, name, clr in [("ax", "X (m/s²)", "#00B4D8"), ("ay", "Y (m/s²)", "#38BDF8"), ("az", "Z (m/s²)", "#818CF8")]:
            fig_3d.add_trace(go.Scatter(x=valid_3d["timestamp"], y=valid_3d[col], mode="lines", name=name, line=dict(color=clr)))
        fig_3d.update_layout(
            title="MPU6050 3-Axis Acceleration (m/s²)",
            height=270,
            paper_bgcolor="#111827",
            plot_bgcolor="#0B1120",
            font=dict(color="#CBD5E1"),
            xaxis=dict(gridcolor="#1E293B"),
            yaxis=dict(gridcolor="#1E293B", title="m/s²"),
        )
        st.plotly_chart(fig_3d, use_container_width=True)

    st.markdown("#### Historical Alert History")
    if filtered_alerts.empty:
        st.caption("No alerts recorded in the selected time range.")
    else:
        cols = ["timestamp", "machine_id", "severity", "affected_parameter", "title", "recommended_action"]
        st.dataframe(filtered_alerts[cols], use_container_width=True, hide_index=True)

    csv_bytes = filtered_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download CSV Report",
        data=csv_bytes,
        file_name=f"nilpeter_{st.session_state.machine_id.lower()}_history_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv",
        mime="text/csv",
    )


def render_settings_page() -> None:
    """Dedicated Settings page for mode, MQTT, Machine ID, polling, thresholds, and DB tools."""
    st.markdown("### System & Hardware Settings")

    col_gen, col_mqtt = st.columns(2)

    with col_gen:
        st.markdown("#### Monitoring Mode & General")
        mode_choice = st.radio(
            "Monitoring Mode",
            options=[MonitoringMode.SIMULATION.value, MonitoringMode.CONNECTED.value],
            index=0 if st.session_state.monitoring_mode == MonitoringMode.SIMULATION else 1,
            help="Use Simulation Mode without hardware, or Connected Mode for live ESP32/Wokwi MQTT telemetry.",
        )
        st.session_state.monitoring_mode = MonitoringMode(mode_choice)

        new_machine_id = st.text_input("Machine ID", value=st.session_state.machine_id)
        if new_machine_id.strip():
            st.session_state.machine_id = new_machine_id.strip()

        st.session_state.poll_interval = st.slider(
            "Polling / Refresh Interval (seconds)",
            min_value=1.0,
            max_value=10.0,
            value=float(st.session_state.poll_interval),
            step=0.5,
        )

        st.markdown("#### Historical Data Utilities")
        b_seed, b_clear = st.columns(2)
        if b_seed.button("Load Sample Data", use_container_width=True):
            seed_sample_history()
            st.success("Sample readings loaded into SQLite.")
        if b_clear.button("Clear Database History", use_container_width=True):
            st.session_state.db.clear_history()
            st.session_state.latest_reading = None
            st.session_state.latest_report = None
            st.session_state.latest_alerts = []
            st.info("Database cleared.")

    with col_mqtt:
        st.markdown("#### MQTT Connection (ESP32 / Wokwi)")
        broker_host = st.text_input("MQTT Broker", value=st.session_state.mqtt_config.broker_host)
        broker_port = st.number_input(
            "MQTT Port", min_value=1, max_value=65535, value=st.session_state.mqtt_config.broker_port
        )
        topic = st.text_input("MQTT Topic", value=st.session_state.mqtt_config.topic)

        c_conn, c_disc = st.columns(2)
        if c_conn.button("Connect to MQTT", use_container_width=True):
            st.session_state.mqtt_config = MQTTConfig(
                broker_host=broker_host.strip(),
                broker_port=int(broker_port),
                topic=topic.strip(),
            )
            st.session_state.mqtt_client.config = st.session_state.mqtt_config
            st.session_state.mqtt_client.processor = SensorProcessor(
                st.session_state.config_manager.thresholds
            )
            st.session_state.mqtt_client.connect()

        if c_disc.button("Disconnect MQTT", use_container_width=True):
            st.session_state.mqtt_client.disconnect()

        mqtt_state = st.session_state.mqtt_client.state
        st.caption(f"Connection Status: **{mqtt_state.value}**")
        if st.session_state.mqtt_client.last_error:
            st.error(st.session_state.mqtt_client.last_error)

    st.markdown("---")
    st.markdown("#### Warning & Critical Thresholds (Illustrative Demonstration Limits)")
    st.caption(
        "These thresholds are configurable for demonstration and testing. "
        "Simple instantaneous acceleration limits are not validated industrial vibration specifications."
    )

    cfg: ConfigManager = st.session_state.config_manager
    with st.form("settings_thresholds_form"):
        t1, t2, t3 = st.columns(3)
        with t1:
            st.markdown("**Acceleration Deviation (m/s²)**")
            acc_w = st.number_input("Warning (≥)", 0.1, 39.0, float(cfg.thresholds["acceleration"].warning_min), 0.1, key="acc_w")
            acc_c = st.number_input("Critical (>)", 0.2, 40.0, float(cfg.thresholds["acceleration"].critical_min), 0.1, key="acc_c")
        with t2:
            st.markdown("**Temperature (°C)**")
            temp_w = st.number_input("Warning (≥)", 0.0, 124.0, float(cfg.thresholds["temperature"].warning_min), 1.0, key="temp_w")
            temp_c = st.number_input("Critical (>)", 1.0, 125.0, float(cfg.thresholds["temperature"].critical_min), 1.0, key="temp_c")
        with t3:
            st.markdown("**Simulated Current (0–10 A)**")
            curr_w = st.number_input("Warning (≥)", 0.1, 9.9, float(cfg.thresholds["current"].warning_min), 0.1, key="curr_w")
            curr_c = st.number_input("Critical (>)", 0.2, 10.0, float(cfg.thresholds["current"].critical_min), 0.1, key="curr_c")

        s1, s2 = st.columns(2)
        if s1.form_submit_button("Save Thresholds", use_container_width=True):
            try:
                cfg.update_threshold("acceleration", acc_w, acc_c)
                cfg.update_threshold("temperature", temp_w, temp_c)
                cfg.update_threshold("current", curr_w, curr_c)
                st.success("Thresholds saved.")
            except ValueError as err:
                st.error(str(err))
        if s2.form_submit_button("Reset to Defaults", use_container_width=True):
            cfg.reset_defaults()
            st.info("Thresholds reset to illustrative defaults.")


def main() -> None:
    inject_industrial_css()
    init_session_state()
    render_compact_sidebar()
    update_telemetry_tick()
    render_top_banner()

    reading = st.session_state.latest_reading
    report = st.session_state.latest_report
    history_df = st.session_state.db.get_readings(limit=300)
    alerts_df = st.session_state.db.get_alerts(limit=150)

    tab_overview, tab_live, tab_history, tab_settings = st.tabs(
        ["Overview", "Live Monitoring", "History", "Settings"]
    )
    with tab_overview:
        render_overview_page(reading, report)
    with tab_live:
        render_live_monitoring_page(reading, report, history_df)
    with tab_history:
        render_history_page(history_df, alerts_df)
    with tab_settings:
        render_settings_page()

    if st.session_state.auto_stream:
        time.sleep(float(st.session_state.poll_interval))
        st.rerun()


if __name__ == "__main__":
    main()
