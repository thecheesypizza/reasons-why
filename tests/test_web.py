from bambuwatch.status import Status
from bambuwatch.web import create_app

NOW = 10_000.0
FULL = Status(state="RUNNING", job_name="benchy", percent=42, remaining_min=65, layer=120, total_layers=300,
              temps={"nozzle": (219.8, 220), "bed": (59.9, 60), "chamber": (38, None)},
              hms=("HMS 03000000_00010000",),
              ams=({"id": "0", "humidity": "4", "trays": [{"slot": "0", "type": "PLA", "color": "FF0000FF", "remain": 80}]},),
              updated_at=NOW - 5)


def client(status):
    app = create_app(lambda: status, clock=lambda: NOW, stale_after=120)
    return app.test_client()


def test_api_status_returns_progress_and_temps():
    data = client(FULL).get("/api/status").get_json()
    assert data["state"] == "RUNNING" and data["percent"] == 42 and data["remaining_min"] == 65
    assert data["temps"]["nozzle"] == {"current": 219.8, "target": 220}
    assert data["errors"] == ["HMS 03000000_00010000"] and data["stale"] is False


def test_page_shows_stale_banner_when_updated_at_old():
    html = client(Status(state="RUNNING", percent=10, updated_at=NOW - 500)).get("/").get_data(as_text=True)
    assert "stale" in html.lower()


def test_page_shows_values_and_refreshes():
    html = client(FULL).get("/").get_data(as_text=True)
    for needle in ("42%", "1h 5m", "120 / 300", "219.8", "benchy", "PLA", "HMS 03000000_00010000", 'http-equiv="refresh"'):
        assert needle in html
    assert "stale" not in html.lower()


def test_page_renders_with_all_fields_none():
    for st in (Status(), Status(updated_at=NOW)):
        res = client(st).get("/")
        assert res.status_code == 200
        assert client(st).get("/api/status").status_code == 200


def test_job_name_is_escaped():
    html = client(Status(job_name="<script>alert(1)</script>", updated_at=NOW)).get("/").get_data(as_text=True)
    assert "<script>alert(1)" not in html


def test_page_has_no_forms_or_control_endpoints():
    app = create_app(lambda: FULL, clock=lambda: NOW)
    assert "<form" not in app.test_client().get("/").get_data(as_text=True).lower()
    for rule in app.url_map.iter_rules():
        assert rule.methods <= {"GET", "HEAD", "OPTIONS"}
