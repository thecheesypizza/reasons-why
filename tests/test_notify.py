import logging

import requests

from bambuwatch.alerts import Alert
from bambuwatch.config import Config
from bambuwatch.notify import send

CFG = Config("10.0.0.5", "SER", "ACCESS", "secret-topic-123", "https://ntfy.example", 8080)
ALERT = Alert("failed", "Print failed: ベンチー", "Error 0300400C", 4)


class Resp:
    def __init__(self, code):
        self.status_code = code


class FakeSession:
    def __init__(self, code=200, exc=None):
        self.code, self.exc, self.calls = code, exc, []

    def post(self, url, json=None, timeout=None):
        self.calls.append((url, json, timeout))
        if self.exc:
            raise self.exc
        return Resp(self.code)


def test_posts_json_with_topic_title_and_priority():
    s = FakeSession()
    assert send(ALERT, CFG, session=s) is True
    url, payload, timeout = s.calls[0]
    assert url == "https://ntfy.example" and "secret-topic-123" not in url
    assert payload == {"topic": "secret-topic-123", "title": "Print failed: ベンチー",
                       "message": "Error 0300400C", "priority": 4}
    assert timeout == 10


def test_returns_false_on_http_error_without_raising():
    assert send(ALERT, CFG, session=FakeSession(code=500)) is False


def test_returns_false_on_network_exception():
    assert send(ALERT, CFG, session=FakeSession(exc=requests.ConnectionError("boom"))) is False


def test_log_output_never_contains_topic(caplog):
    caplog.set_level(logging.DEBUG)
    send(ALERT, CFG, session=FakeSession(exc=requests.ConnectionError("failed posting to secret-topic-123")))
    send(ALERT, CFG, session=FakeSession(code=403))
    assert "secret-topic-123" not in caplog.text and caplog.text != ""
