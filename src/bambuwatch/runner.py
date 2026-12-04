import logging
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable

from bambuwatch import notify
from bambuwatch.alerts import Alert, AlertEngine
from bambuwatch.config import Config
from bambuwatch.status import Status, merge_report

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 20  # at the 30s loop interval this retries for about 10 minutes
MAX_AGE = 1800.0   # an alert older than 30 minutes is no longer worth sending


@dataclass
class _Pending:
    alert: Alert
    queued_at: float
    attempts: int = 0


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
        self._alert_lock = threading.Lock()  # on_report (MQTT thread) and tick (loop thread) both drive the engine
        self._send_lock = threading.Lock()
        self._pending: deque[_Pending] = deque()
        self._wake = threading.Event()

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
        """Queue the alerts for a status. Sending happens in flush(), never on the caller's (MQTT) thread."""
        with self._alert_lock:
            alerts = self._engine.update(status)
        if alerts:
            now = self._clock()
            with self._send_lock:
                self._pending.extend(_Pending(a, now) for a in alerts)
            self._wake.set()

    def flush(self) -> None:
        """Send queued alerts in order. A failed alert stays at the head for the next flush, up to
        MAX_ATTEMPTS tries or MAX_AGE seconds, so an ntfy outage delays alerts instead of losing them."""
        with self._send_lock:
            while self._pending:
                item = self._pending[0]
                if self._clock() - item.queued_at > MAX_AGE:
                    log.warning("dropping %s alert: too old to send", item.alert.kind)
                    self._pending.popleft()
                    continue
                try:
                    ok = self._send(item.alert, self._cfg)
                except Exception as e:
                    log.warning("sending %s alert failed: %s", item.alert.kind, type(e).__name__)
                    ok = False
                if ok:
                    self._pending.popleft()
                    continue
                item.attempts += 1
                if item.attempts >= MAX_ATTEMPTS:
                    log.warning("giving up on %s alert after %d attempts", item.alert.kind, item.attempts)
                    self._pending.popleft()
                    continue
                break

    def run_loop(self, stop: threading.Event, interval: float = 30.0) -> None:
        """Every `interval` seconds, or sooner when an alert is queued: check for staleness and flush."""
        while not stop.is_set():
            self._wake.wait(interval)
            self._wake.clear()
            if stop.is_set():
                break
            try:
                self.tick()
                self.flush()
            except Exception:
                log.exception("watcher loop iteration failed")
