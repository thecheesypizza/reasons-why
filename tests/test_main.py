from bambuwatch.config import Config
from bambuwatch.runner import MAX_ATTEMPTS, MAX_AGE, Watcher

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
    w.flush()
    assert [a.kind for a in sent] == ["finished"]
    assert w.status().state == "FINISH" and w.status().job_name == "benchy"


def test_on_report_does_not_send_inline():
    sent = []
    w = Watcher(CFG, send=lambda a, c: sent.append(a) or True, clock=Clock())
    w.on_report(report(gcode_state="RUNNING", subtask_name="x", mc_percent=10))
    w.on_report(report(gcode_state="FINISH"))
    assert sent == []  # the MQTT thread must never block on the network
    w.flush()
    assert len(sent) == 1


def test_failed_send_is_retried_on_a_later_flush():
    results = iter([False, True])
    calls = []

    def send(alert, cfg):
        calls.append(alert.kind)
        return next(results)

    w = Watcher(CFG, send=send, clock=Clock())
    w.on_report(report(gcode_state="RUNNING", subtask_name="x", mc_percent=10))
    w.on_report(report(gcode_state="FINISH"))
    w.flush()
    w.flush()
    w.flush()
    assert calls == ["finished", "finished"]  # retried once, then delivered and not sent again


def test_send_exception_keeps_alert_for_retry_and_loop_alive():
    calls = []

    def send(alert, cfg):
        calls.append(alert.kind)
        if len(calls) == 1:
            raise RuntimeError("ntfy exploded")
        return True

    w = Watcher(CFG, send=send, clock=Clock())
    w.on_report(report(gcode_state="RUNNING", subtask_name="x", mc_percent=10))
    w.on_report(report(gcode_state="PAUSE"))
    w.on_report(report(gcode_state="FINISH"))
    w.flush()
    w.flush()
    assert calls == ["attention", "attention", "finished"]  # order kept, nothing lost
    assert w.status().state == "FINISH"


def test_alert_is_dropped_after_max_attempts():
    calls = []
    w = Watcher(CFG, send=lambda a, c: calls.append(1) or False, clock=Clock())
    w.on_report(report(gcode_state="RUNNING", subtask_name="x", mc_percent=10))
    w.on_report(report(gcode_state="FINISH"))
    for _ in range(MAX_ATTEMPTS + 5):
        w.flush()
    assert len(calls) == MAX_ATTEMPTS


def test_old_alert_expires_instead_of_retrying_forever():
    calls, clock = [], Clock()
    w = Watcher(CFG, send=lambda a, c: calls.append(1) or False, clock=clock)
    w.on_report(report(gcode_state="RUNNING", subtask_name="x", mc_percent=10))
    w.on_report(report(gcode_state="FINISH"))
    w.flush()
    clock.t += MAX_AGE + 1
    w.flush()
    assert len(calls) == 1


def test_tick_queues_offline_alert_when_reports_stop():
    sent, clock = [], Clock()
    w = Watcher(CFG, send=lambda a, c: sent.append(a) or True, clock=clock)
    w.on_report(report(gcode_state="RUNNING", subtask_name="x", mc_percent=10))
    clock.t += 300
    w.tick()
    w.tick()
    w.flush()
    assert [a.kind for a in sent] == ["offline"]
