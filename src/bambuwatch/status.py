from dataclasses import dataclass, field, replace
from typing import Any

STATES = {"IDLE", "RUNNING", "PAUSE", "FINISH", "FAILED"}


@dataclass(frozen=True)
class Status:
    state: str = "UNKNOWN"
    job_name: str | None = None
    percent: int | None = None
    remaining_min: int | None = None
    layer: int | None = None
    total_layers: int | None = None
    # key -> (current, target); keys like "nozzle", "nozzle2", "bed", "chamber"
    temps: dict[str, tuple[float | None, float | None]] = field(default_factory=dict)
    print_error: int = 0
    hms: tuple[str, ...] = ()
    ams: tuple[dict, ...] = ()
    updated_at: float | None = None

    @property
    def errors(self) -> list[str]:
        out = list(self.hms)
        if self.print_error:
            out.append(f"Error {self.print_error:08X}")
        return out


def _map_single_nozzle(p: dict[str, Any]) -> dict[str, tuple[str, Any]]:
    """Classic single-nozzle layout: flat *_temper keys. Returns {temp_key: (cur_key, target_key)} values."""
    out = {}
    for key, cur, tgt in (
        ("nozzle", "nozzle_temper", "nozzle_target_temper"),
        ("bed", "bed_temper", "bed_target_temper"),
        ("chamber", "chamber_temper", None),
    ):
        if cur in p or (tgt and tgt in p):
            out[key] = (p.get(cur), p.get(tgt) if tgt else None, cur in p, bool(tgt and tgt in p))
    return out


# One mapper per known report layout. Task 5 adds the X2D dual-nozzle mapper once a real capture exists.
_TEMP_MAPPERS = [_map_single_nozzle]


def _merge_temps(prev: dict, p: dict) -> dict:
    temps = dict(prev)
    for mapper in _TEMP_MAPPERS:
        for key, (cur, tgt, has_cur, has_tgt) in mapper(p).items():
            old_cur, old_tgt = temps.get(key, (None, None))
            temps[key] = (cur if has_cur else old_cur, tgt if has_tgt else old_tgt)
    return temps


def _hms(raw: Any) -> tuple[str, ...]:
    out = []
    for item in raw or []:
        try:
            out.append(f"HMS {int(item['attr']):08X}_{int(item['code']):08X}")
        except (KeyError, TypeError, ValueError):
            continue
    return tuple(out)


def _ams(raw: Any) -> tuple[dict, ...]:
    units = []
    for unit in (raw or {}).get("ams", []) if isinstance(raw, dict) else []:
        trays = [
            {"slot": t.get("id"), "type": t.get("tray_type"), "color": t.get("tray_color"), "remain": t.get("remain")}
            for t in unit.get("tray", [])
            if isinstance(t, dict)
        ]
        units.append({"id": unit.get("id"), "humidity": unit.get("humidity"), "trays": trays})
    return tuple(units)


def merge_report(prev: Status, raw: dict, now: float) -> Status:
    p = raw.get("print") if isinstance(raw, dict) else None
    if not isinstance(p, dict):
        return prev
    changes: dict[str, Any] = {"updated_at": now, "temps": _merge_temps(prev.temps, p)}
    if "gcode_state" in p:
        changes["state"] = p["gcode_state"] if p["gcode_state"] in STATES else "UNKNOWN"
    for src, dst in (
        ("subtask_name", "job_name"),
        ("mc_percent", "percent"),
        ("mc_remaining_time", "remaining_min"),
        ("layer_num", "layer"),
        ("total_layer_num", "total_layers"),
    ):
        if src in p:
            changes[dst] = p[src]
    if "print_error" in p:
        changes["print_error"] = int(p["print_error"] or 0)
    if "hms" in p:
        changes["hms"] = _hms(p["hms"])
    if "ams" in p and p["ams"]:
        changes["ams"] = _ams(p["ams"])
    return replace(prev, **changes)
