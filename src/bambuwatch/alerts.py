import time
from dataclasses import dataclass
from typing import Callable

from bambuwatch.status import Status

MILESTONES = (25, 50, 75)
NEAR_START_PERCENT = 5  # a print first seen at or below this is timed from first sight


@dataclass(frozen=True)
class Alert:
    kind: str  # finished | failed | attention | milestone | offline | online
    title: str
    body: str
    priority: int = 3


def _fmt_duration(seconds: float) -> str:
    minutes = int(seconds // 60)
    h, m = divmod(minutes, 60)
    return f"{h}h {m}m" if h else f"{m}m"


class AlertEngine:
    """Edge-triggered: calling update() repeatedly with an unchanged status emits nothing new."""

    def __init__(self, clock: Callable[[], float] = time.time, stale_after: float = 120.0):
        self._clock = clock
        self._stale_after = stale_after
        self._created = clock()
        self._prev: Status | None = None
        self._offline = False
        self._fired: set[int] = set()
        self._seen_errors: set[str] = set()
        self._job_started: float | None = None

    def update(self, status: Status) -> list[Alert]:
        now = self._clock()
        ref = status.updated_at if status.updated_at is not None else self._created
        if now - ref > self._stale_after:
            if self._offline:
                return []
            self._offline = True
            return [Alert("offline", "Printer offline", "No data from the printer. Check power and Wi-Fi.", 3)]
        out: list[Alert] = []
        if self._offline:
            self._offline = False
            out.append(Alert("online", "Printer back online", "Receiving status again.", 3))
        if status.updated_at is None:
            return out
        out += self._transitions(status, now)
        self._prev = status
        return out

    def _transitions(self, status: Status, now: float) -> list[Alert]:
        prev = self._prev
        job = status.job_name or "Print"
        if prev is None:
            self._seed(status, now)
            return []
        out: list[Alert] = []
        new_print = status.state == "RUNNING" and (
            prev.state not in ("RUNNING", "PAUSE")
            or (prev.job_name is not None and status.job_name not in (None, prev.job_name))
        )
        if new_print:
            self._fired = set()
            self._job_started = now
        changed = status.state != prev.state
        if changed and status.state == "FINISH":
            took = f" Took {_fmt_duration(now - self._job_started)}." if self._job_started else ""
            out.append(Alert("finished", f"Print finished: {job}", f"{job} is done.{took}", 3))
        elif changed and status.state == "FAILED":
            codes = ", ".join(status.errors) or "no error code reported"
            out.append(Alert("failed", f"Print failed: {job}", f"{job} failed. {codes}", 4))
        elif changed and status.state == "PAUSE":
            codes = f" {', '.join(status.errors)}" if status.errors else ""
            out.append(Alert("attention", f"Print paused: {job}", f"{job} needs attention.{codes}", 4))
        new_errors = [e for e in status.errors if e not in self._seen_errors]
        self._seen_errors = set(status.errors)
        if new_errors and not out and status.state != "FAILED":
            out.append(Alert("attention", f"Printer error: {job}", ", ".join(new_errors), 4))
        if status.state == "RUNNING" and status.percent is not None:
            crossed = [m for m in MILESTONES if m <= status.percent and m not in self._fired]
            if crossed:
                self._fired |= set(crossed)
                m = max(crossed)
                left = f" {status.remaining_min} min left." if status.remaining_min is not None else ""
                out.append(Alert("milestone", f"{m}% done: {job}", f"{job} is {status.percent}% complete.{left}", 3))
        return out

    def _seed(self, status: Status, now: float) -> None:
        """First status ever seen: take it as the baseline without alerting."""
        self._seen_errors = set(status.errors)
        if status.state in ("RUNNING", "PAUSE") and status.percent is not None:
            self._fired = {m for m in MILESTONES if m <= status.percent}
            if status.percent <= NEAR_START_PERCENT:
                self._job_started = now
