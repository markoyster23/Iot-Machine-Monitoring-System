"""MQTT communication layer for receiving live ESP32 telemetry."""

import json
import queue
import threading
from datetime import datetime, timezone
from typing import List, Optional

import paho.mqtt.client as mqtt

from src.config import MQTTConfig
from src.models import ConnectionState, SensorReading
from src.sensor_processor import SensorProcessor, SensorValidationError


class MQTTTelemetryClient:
    """Thread-safe MQTT subscriber that validates ESP32 JSON telemetry payloads."""

    def __init__(
        self,
        config: Optional[MQTTConfig] = None,
        processor: Optional[SensorProcessor] = None,
    ) -> None:
        self.config = config or MQTTConfig()
        self.processor = processor or SensorProcessor()
        self._incoming_queue: queue.Queue[SensorReading] = queue.Queue(maxsize=500)
        self._lock = threading.Lock()
        self._state: ConnectionState = ConnectionState.DISCONNECTED
        self._last_error: Optional[str] = None
        self._last_message_time: Optional[datetime] = None
        self._client: Optional[mqtt.Client] = None

    @property
    def state(self) -> ConnectionState:
        with self._lock:
            return self._state

    @property
    def last_error(self) -> Optional[str]:
        with self._lock:
            return self._last_error

    @property
    def last_message_time(self) -> Optional[datetime]:
        with self._lock:
            return self._last_message_time

    def connect(self, timeout_sec: float = 15.0) -> bool:
        """Attempt to connect to the configured MQTT broker without faking success."""
        self.disconnect()
        with self._lock:
            self._state = ConnectionState.CONNECTING
            self._last_error = None

        connected_event = threading.Event()

        def on_connect(client, userdata, flags, reason_code, properties=None):
            if reason_code == 0:
                client.subscribe(self.config.topic)
                with self._lock:
                    self._state = ConnectionState.CONNECTED
                    self._last_error = None
                connected_event.set()
            else:
                with self._lock:
                    self._state = ConnectionState.ERROR
                    self._last_error = f"Broker rejected connection (code={reason_code})."
                connected_event.set()

        def on_disconnect(client, userdata, flags, reason_code, properties=None):
            with self._lock:
                if self._state != ConnectionState.ERROR:
                    self._state = ConnectionState.DISCONNECTED

        def on_message(client, userdata, msg):
            self.handle_raw_message(msg.payload)

        try:
            client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id=self.config.client_id,
            )
            client.on_connect = on_connect
            client.on_disconnect = on_disconnect
            client.on_message = on_message
            # Enable TLS encryption for secure MQTT connection
            client.tls_set()

            # Connect to MQTT broker
            client.connect(
            self.config.broker_host,
            self.config.broker_port,
            self.config.keepalive
)
            client.loop_start()
            self._client = client

            connected_event.wait(timeout=timeout_sec)
            with self._lock:
                if self._state == ConnectionState.CONNECTING:
                    self._state = ConnectionState.ERROR
                    self._last_error = (
                        f"Timed out connecting to {self.config.broker_host}:{self.config.broker_port}."
                    )
                    return False
                return self._state == ConnectionState.CONNECTED
        except Exception as exc:
            with self._lock:
                self._state = ConnectionState.ERROR
                self._last_error = str(exc)
            self.disconnect(keep_error=True)
            return False

    def disconnect(self, keep_error: bool = False) -> None:
        """Cleanly disconnect from the MQTT broker."""
        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None
        with self._lock:
            if not keep_error:
                self._state = ConnectionState.DISCONNECTED
                self._last_error = None

    def handle_raw_message(self, payload_bytes: bytes) -> Optional[SensorReading]:
        """Parse and validate an incoming MQTT JSON payload; returns None if invalid."""
        try:
            decoded = payload_bytes.decode("utf-8")
            data = json.loads(decoded)
            reading = self.processor.parse_payload(data, source="mqtt")
            if self._incoming_queue.full():
                try:
                    self._incoming_queue.get_nowait()
                except queue.Empty:
                    pass
            self._incoming_queue.put_nowait(reading)
            with self._lock:
                self._last_message_time = datetime.now(timezone.utc)
            return reading
        except (UnicodeDecodeError, json.JSONDecodeError, SensorValidationError) as exc:
            with self._lock:
                self._last_error = f"Invalid MQTT payload ignored: {exc}"
            return None

    def drain_readings(self) -> List[SensorReading]:
        """Drain all queued validated readings received since last poll."""
        readings: List[SensorReading] = []
        while True:
            try:
                readings.append(self._incoming_queue.get_nowait())
            except queue.Empty:
                break
        return readings
