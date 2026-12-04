import time
from typing import Callable

from flask import Flask, jsonify, render_template_string

from bambuwatch.status import Status

PAGE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="10">
<title>Printer status</title>
<style>
 body{margin:0;padding:12px;background:#111;color:#eee;font:18px/1.35 system-ui,sans-serif}
 h1{font-size:1.1em;margin:0 0 4px;color:#9ad}
 .big{font-size:2.4em;font-weight:700}
 .bar{height:14px;background:#333;border-radius:7px;overflow:hidden;margin:6px 0 10px}
 .bar>div{height:100%;background:#4c8}
 .banner{background:#a60;color:#fff;padding:6px 10px;border-radius:6px;margin-bottom:10px}
 .err{background:#900;color:#fff;padding:6px 10px;border-radius:6px;margin:6px 0}
 table{width:100%;border-collapse:collapse} td{padding:3px 0} td+td{text-align:right}
 .dim{color:#888}
</style></head><body>
{% if stale %}<div class="banner">Data is stale{% if age is not none %} (last update {{ age }} ago){% else %}: no data received yet{% endif %}</div>{% endif %}
<h1>{{ s.state }}{% if s.job_name %} · {{ s.job_name }}{% endif %}</h1>
<div class="big">{{ s.percent if s.percent is not none else "–" }}%</div>
<div class="bar"><div style="width:{{ s.percent or 0 }}%"></div></div>
<table>
<tr><td>Time left</td><td>{{ time_left }}</td></tr>
<tr><td>Layer</td><td>{% if s.layer is not none %}{{ s.layer }} / {{ s.total_layers if s.total_layers is not none else "–" }}{% else %}–{% endif %}</td></tr>
</table>
{% for e in s.errors %}<div class="err">{{ e }}</div>{% endfor %}
{% if s.temps %}<h1 style="margin-top:12px">Temperatures</h1><table>
{% for name, t in s.temps.items() %}<tr><td>{{ name }}</td><td>{{ t[0] if t[0] is not none else "–" }}{% if t[1] %} / {{ t[1] }}{% endif %} °C</td></tr>{% endfor %}
</table>{% endif %}
{% if s.ams %}<h1 style="margin-top:12px">AMS</h1>
{% for unit in s.ams %}<div class="dim">Unit {{ unit.id }} · humidity {{ unit.humidity if unit.humidity is not none else "–" }}</div><table>
{% for t in unit.trays %}<tr><td>Slot {{ t.slot }} {{ t.type or "empty" }}</td><td>{{ t.remain if t.remain is not none else "–" }}%</td></tr>{% endfor %}
</table>{% endfor %}{% endif %}
</body></html>"""


def _fmt_minutes(minutes: int | None) -> str:
    if minutes is None:
        return "–"
    h, m = divmod(int(minutes), 60)
    return f"{h}h {m}m" if h else f"{m}m"


def _fmt_age(seconds: float) -> str:
    return _fmt_minutes(int(seconds // 60)) if seconds >= 60 else f"{int(seconds)}s"


def create_app(get_status: Callable[[], Status], clock: Callable[[], float] = time.time,
               stale_after: float = 120.0) -> Flask:
    app = Flask(__name__)

    def view():
        s = get_status()
        age = None if s.updated_at is None else max(0.0, clock() - s.updated_at)
        return s, age, age is None or age > stale_after

    @app.get("/")
    def index():
        s, age, stale = view()
        return render_template_string(PAGE, s=s, stale=stale, age=None if age is None else _fmt_age(age),
                                      time_left=_fmt_minutes(s.remaining_min))

    @app.get("/api/status")
    def api_status():
        s, age, stale = view()
        return jsonify(
            state=s.state, job_name=s.job_name, percent=s.percent, remaining_min=s.remaining_min,
            layer=s.layer, total_layers=s.total_layers, errors=s.errors, ams=list(s.ams),
            temps={k: {"current": v[0], "target": v[1]} for k, v in s.temps.items()},
            updated_at=s.updated_at, stale=stale,
        )

    return app
