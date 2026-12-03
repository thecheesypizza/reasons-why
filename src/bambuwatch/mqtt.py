import json
import logging
import ssl
import uuid
from typing import Any, Callable

import paho.mqtt.client as mqtt

from bambuwatch.config import Config

log = logging.getLogger(__name__)

PORT = 8883
USERNAME = "bblp"


def format_report(raw: dict, cfg: Config) -> str:
    """Pretty JSON for display with the access code removed."""
    return json.dumps(raw, indent=2, ensure_ascii=False).replace(cfg.access_code, "[REDACTED]")


class PrinterClient:
    """Read-only local MQTT connection to the printer. Only publishes the status `pushall` request."""

    def __init__(self, cfg: Config, on_report: Callable[[dict], None], client: Any = None):
        self._cfg = cfg
        self._on_report = on_report
        self._report_topic = f"device/{cfg.serial}/report"
        self._request_topic = f"device/{cfg.serial}/request"
        c = client or mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"bambuwatch-{uuid.uuid4().hex[:8]}")
        c.username_pw_set(USERNAME, cfg.access_code)
        c.tls_set(cert_reqs=ssl.CERT_NONE)  # the printer uses a self-signed certificate
        c.tls_insecure_set(True)
        c.reconnect_delay_set(1, 60)
        c.on_connect = self._handle_connect
        c.on_message = self._handle_message
        self._client = c

    def start(self) -> None:
        self._client.connect_async(self._cfg.printer_ip, PORT, keepalive=60)
        self._client.loop_start()

    def stop(self) -> None:
        self._client.loop_stop()
        self._client.disconnect()

    def _handle_connect(self, client, userdata, flags, reason_code, properties=None) -> None:
        if getattr(reason_code, "is_failure", reason_code != 0):
            log.warning("printer MQTT connect refused: %s", reason_code)
            return
        client.subscribe(self._report_topic)
        client.publish(self._request_topic, json.dumps({"pushing": {"sequence_id": "0", "command": "pushall"}}))

    def _handle_message(self, client, userdata, msg) -> None:
        try:
            data = json.loads(msg.payload)
        except (ValueError, TypeError):
            return
        if not isinstance(data, dict):
            return
        try:
            self._on_report(data)
        except Exception:
            log.exception("report handler failed")
