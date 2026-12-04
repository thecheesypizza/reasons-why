from dataclasses import replace

from bambuwatch.alerts import AlertEngine
from bambuwatch.status import Status


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make(clock, **kw):
    base = dict(state="RUNNING", job_name="benchy", percent=0, updated_at=clock.t)
    base.update(kw)
    return Status(**base)


def engine():
    c = Clock()
    return c, AlertEngine(clock=c, stale_after=120)


def kinds(alerts):
    return [a.kind for a in alerts]


def test_finish_alert_includes_job_name():
    c, e = engine()
    e.update(make(c, percent=1))
    c.t += 3600
    alerts = e.update(make(c, state="FINISH", percent=100))
    assert kinds(alerts) == ["finished"]
    assert "benchy" in alerts[0].body and "1h" in alerts[0].body


def test_failed_alert_includes_error_code():
    c, e = engine()
    e.update(make(c, percent=10))
    alerts = e.update(make(c, state="FAILED", print_error=0x0300400C))
    assert kinds(alerts) == ["failed"]
    assert "0300400C" in alerts[0].body and alerts[0].priority == 4


def test_pause_alerts_once():
    c, e = engine()
    e.update(make(c, percent=10))
    assert kinds(e.update(make(c, state="PAUSE", percent=10))) == ["attention"]
    assert e.update(make(c, state="PAUSE", percent=10)) == []


def test_new_error_while_running_alerts_once():
    c, e = engine()
    e.update(make(c, percent=10))
    s = make(c, percent=10, hms=("HMS 07000000_00010001",))
    assert kinds(e.update(s)) == ["attention"]
    assert e.update(s) == []


def test_milestones_fire_once_each_at_25_50_75():
    c, e = engine()
    fired = []
    for pct in (5, 24, 25, 26, 49, 50, 74, 75, 76, 99):
        fired += [a.title for a in e.update(make(c, percent=pct)) if a.kind == "milestone"]
    assert len(fired) == 3
    assert "25%" in fired[0] and "50%" in fired[1] and "75%" in fired[2]


def test_milestones_reset_on_new_print():
    c, e = engine()
    for pct in (5, 30):
        e.update(make(c, percent=pct))
    e.update(make(c, state="FINISH", percent=100))
    e.update(make(c, state="RUNNING", job_name="second", percent=1))
    assert kinds(e.update(make(c, job_name="second", percent=26))) == ["milestone"]


def test_no_alert_on_first_status_seen_while_already_running():
    c, e = engine()
    assert e.update(make(c, percent=60)) == []
    assert kinds(e.update(make(c, percent=76))) == ["milestone"]  # only 75 is still ahead


def test_stale_status_alerts_offline_once_then_online_on_recovery():
    c, e = engine()
    s = make(c, percent=10)
    e.update(s)
    c.t += 200
    assert kinds(e.update(s)) == ["offline"]
    c.t += 30
    assert e.update(s) == []
    assert kinds(e.update(replace(s, updated_at=c.t))) == ["online"]


def test_never_received_status_alerts_offline_after_grace():
    c, e = engine()
    assert e.update(Status()) == []
    c.t += 200
    assert kinds(e.update(Status())) == ["offline"]
    assert e.update(Status()) == []
