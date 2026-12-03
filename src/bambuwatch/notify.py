import logging

import requests

from bambuwatch.alerts import Alert
from bambuwatch.config import Config

log = logging.getLogger(__name__)


def send(alert: Alert, cfg: Config, session=requests) -> bool:
    """Publish an alert to ntfy. Never raises; never logs the topic or exception text."""
    payload = {"topic": cfg.ntfy_topic, "title": alert.title, "message": alert.body, "priority": alert.priority}
    try:
        resp = session.post(cfg.ntfy_server, json=payload, timeout=10)
    except Exception as e:  # network errors can echo the topic in their text, so log the type only
        log.warning("ntfy send failed for %s alert: %s", alert.kind, type(e).__name__)
        return False
    if resp.status_code >= 400:
        log.warning("ntfy rejected %s alert: HTTP %s", alert.kind, resp.status_code)
        return False
    return True
