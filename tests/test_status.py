import json
from pathlib import Path

from bambuwatch.status import Status, merge_report

FIX = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIX / name).read_text())


def test_merge_updates_known_fields():
    s = merge_report(Status(), load("report_single_nozzle.json"), now=1000.0)
    assert s.state == "RUNNING" and s.job_name == "benchy"
    assert s.percent == 42 and s.remaining_min == 65
    assert (s.layer, s.total_layers) == (120, 300)
    assert s.temps["nozzle"] == (219.8, 220)
    assert s.temps["bed"] == (59.9, 60)
    assert s.temps["chamber"][0] == 38
    assert s.updated_at == 1000.0
    assert s.ams[0]["trays"][0]["type"] == "PLA"
    assert s.errors == ["HMS 03000000_00010000"]


def test_partial_report_keeps_previous_values():
    first = merge_report(Status(), load("report_single_nozzle.json"), now=1.0)
    second = merge_report(first, {"print": {"mc_percent": 50, "nozzle_temper": 221.0}}, now=2.0)
    assert second.percent == 50
    assert second.temps["nozzle"] == (221.0, 220)  # target kept
    assert second.temps["bed"] == (59.9, 60)
    assert second.job_name == "benchy" and second.updated_at == 2.0


def test_unknown_state_maps_to_unknown():
    s = merge_report(Status(), {"print": {"gcode_state": "SOMETHING_NEW"}}, now=1.0)
    assert s.state == "UNKNOWN"


def test_missing_fields_do_not_raise():
    for raw in ({}, {"print": {}}, {"info": {"x": 1}}, {"print": {"hms": None, "ams": None}}):
        s = merge_report(Status(), raw, now=5.0)
        assert s.percent is None and s.temps == {} and s.errors == []


def test_print_error_code_shows_in_errors_and_clears():
    s = merge_report(Status(), {"print": {"print_error": 0x0300400C}}, now=1.0)
    assert s.errors == ["Error 0300400C"]
    s = merge_report(s, {"print": {"print_error": 0}}, now=2.0)
    assert s.errors == []
