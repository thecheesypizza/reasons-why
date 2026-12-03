from bambuwatch.config import Config
from bambuwatch.runner import Watcher

CFG = Config("10.0.0.5", "SER", "ACCESS", "topic", "https://ntfy.sh", 8080)


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def report(**p):
    return {"print": p}


def test_report_flows_through_to_alert_and_status():
    sent, clock = [], Clock()
    w = Watcher(CFG, send=lambda a, c: sent.append(a) or True, clock=clock)
    w.on_report(report(gcode_state="RUNNING", subtask_name="benchy", mc_percent=10))
    w.on_report(report(gcode_state="FINISH", mc_percent=100))
    assert [a.kind for a in sent] == ["finished"]
    assert w.status().state == "FINISH" and w.status().job_name == "benchy"


def test_notify_failure_does_not_stop_the_loop():
    calls, clock = [], Clock()

    def flaky(alert, cfg):
        calls.append(alert.kind)
        if len(calls) == 1:
            raise RuntimeError("ntfy exploded")
        return False

    w = Watcher(CFG, send=flaky, clock=clock)
    w.on_report(report(gcode_state="RUNNING", subtask_name="x", mc_percent=10))
    w.on_report(report(gcode_state="PAUSE"))   # send raises
    w.on_report(report(gcode_state="FINISH"))  # still handled, send returns False
    assert calls == ["attention", "finished"]
    assert w.status().state == "FINISH"


def test_tick_sends_offline_alert_when_reports_stop():
    sent, clock = [], Clock()
    w = Watcher(CFG, send=lambda a, c: sent.append(a) or True, clock=clock)
    w.on_report(report(gcode_state="RUNNING", subtask_name="x", mc_percent=10))
    clock.t += 300
    w.tick()
    w.tick()
    assert [a.kind for a in sent] == ["offline"]
