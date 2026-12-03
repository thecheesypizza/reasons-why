import logging
import threading
import time
from typing import Callable

from bambuwatch import notify
from bambuwatch.alerts import Alert, AlertEngine
from bambuwatch.config import Config
from bambuwatch.status import Status, merge_report

log = logging.getLogger(__name__)


class Watcher:
    """Merges printer reports into one Status and sends the alerts the engine derives from it."""

    def __init__(self, cfg: Config, send: Callable[[Alert, Config], bool] = notify.send,
                 clock: Callable[[], float] = time.time):
        self._cfg = cfg
        self._send = send
        self._clock = clock
        self._engine = AlertEngine(clock=clock)
        self._status = Status()
        self._status_lock = threading.Lock()
        self._alert_lock = threading.Lock()  # on_report (MQTT thread) and tick (timer thread) both drive the engine

    def status(self) -> Status:
        with self._status_lock:
            return self._status

    def on_report(self, raw: dict) -> None:
        with self._status_lock:
            self._status = merge_report(self._status, raw, self._clock())
            current = self._status
        self._dispatch(current)

    def tick(self) -> None:
        self._dispatch(self.status())

    def _dispatch(self, status: Status) -> None:
        with self._alert_lock:
            alerts = self._engine.update(status)
        for alert in alerts:
            try:
                self._send(alert, self._cfg)
            except Exception as e:
                log.warning("sending %s alert failed: %s", alert.kind, type(e).__name__)

    def run_ticker(self, stop: threading.Event, interval: float = 30.0) -> None:
        while not stop.wait(interval):
            try:
                self.tick()
            except Exception:
                log.exception("tick failed")
