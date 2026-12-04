import json

from bambuwatch.config import Config
from bambuwatch.mqtt import PrinterClient, format_report

CFG = Config("10.0.0.5", "SER123", "ACCESSCODE", "topic", "https://ntfy.sh", 8080)


class FakeMsg:
    def __init__(self, payload: bytes):
        self.payload = payload


class FakeClient:
    def __init__(self):
        self.subscribed, self.published, self.creds, self.insecure, self.connected = [], [], None, None, None
        self.on_connect = self.on_message = None

    def username_pw_set(self, u, p): self.creds = (u, p)
    def tls_set(self, **kw): pass
    def tls_insecure_set(self, v): self.insecure = v
    def reconnect_delay_set(self, *a, **kw): pass
    def subscribe(self, topic): self.subscribed.append(topic)
    def publish(self, topic, payload): self.published.append((topic, json.loads(payload)))
    def connect_async(self, host, port, keepalive=60): self.connected = (host, port)
    def loop_start(self): pass
    def loop_stop(self): pass
    def disconnect(self): pass


def make():
    reports, fake = [], FakeClient()
    pc = PrinterClient(CFG, reports.append, client=fake)
    return pc, fake, reports


def test_uses_printer_credentials_and_tls_without_verification():
    pc, fake, _ = make()
    pc.start()
    assert fake.creds == ("bblp", "ACCESSCODE") and fake.insecure is True
    assert fake.connected == ("10.0.0.5", 8883)


def test_on_connect_subscribes_and_requests_pushall():
    _, fake, _ = make()
    fake.on_connect(fake, None, {}, 0, None)
    assert fake.subscribed == ["device/SER123/report"]
    assert fake.published == [("device/SER123/request", {"pushing": {"sequence_id": "0", "command": "pushall"}})]


def test_failed_connect_does_not_subscribe():
    class Failed:
        is_failure = True
    _, fake, _ = make()
    fake.on_connect(fake, None, {}, Failed(), None)
    assert fake.subscribed == [] and fake.published == []


def test_message_json_is_passed_to_callback():
    _, fake, reports = make()
    fake.on_message(fake, None, FakeMsg(b'{"print": {"mc_percent": 5}}'))
    assert reports == [{"print": {"mc_percent": 5}}]


def test_bad_json_is_ignored():
    _, fake, reports = make()
    fake.on_message(fake, None, FakeMsg(b"not json"))
    fake.on_message(fake, None, FakeMsg(b"[1, 2]"))
    assert reports == []


def test_callback_exception_does_not_propagate():
    def boom(_):
        raise RuntimeError("bad consumer")
    fake = FakeClient()
    PrinterClient(CFG, boom, client=fake)
    fake.on_message(fake, None, FakeMsg(b'{"print": {}}'))  # must not raise


def test_format_report_redacts_access_code():
    out = format_report({"print": {"note": "code is ACCESSCODE"}}, CFG)
    assert "ACCESSCODE" not in out and "[REDACTED]" in out
