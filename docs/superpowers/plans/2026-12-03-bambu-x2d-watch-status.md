# Bambu X2D Watch Status Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Windows background watcher that reads the Bambu X2D's local MQTT feed, sends ntfy alerts, and serves a small-screen status page.

**Architecture:** `mqtt.py` feeds raw report dicts into `status.py`, which merges the printer's partial reports into one `Status`. `alerts.py` compares the previous and current `Status` and emits `Alert`s, which `notify.py` posts to ntfy. `web.py` serves the latest `Status` as HTML and JSON. `__main__.py` wires these together and offers a `probe` command.

**Tech Stack:** Python 3.11+, paho-mqtt 2.x, requests, Flask, pytest. Windows Task Scheduler for autostart, Tailscale for remote access.

**Spec:** `docs/superpowers/specs/2026-12-03-bambu-x2d-watch-status-design.md`

## Global Constraints

- Read-only: never publish anything to the printer except the status `pushall` request.
- Local MQTT: host = printer IP, port 8883, TLS (self-signed cert accepted), username `bblp`, password = LAN access code, subscribe `device/<serial>/report`.
- No Developer Mode, no LAN-only mode. Handy must keep working.
- Config in git-ignored `config.toml` (printer IP, serial, access code, ntfy topic, web port). Never log or commit the access code or ntfy topic.
- Status page is read-only, no print controls, bound to all interfaces so Tailscale can reach it, never exposed publicly.
- Alerts: finished (job name, total time), failed or error (HMS/print error code), paused or needs attention, milestones at 25/50/75%.
- Status page shows progress, time left, layer, nozzle(s)/bed/chamber current and target temps, AMS state, active errors.

## Review Focus

- Printer offline or unreachable at startup or mid-print: page shows a "stale since <time>" banner and one alert is sent, not a flood.
- Partial reports (printer sends deltas): a report missing temps must not blank earlier values.
- A new print starts after a finished one: milestones reset and fire again; the same milestone never fires twice in one print.
- Missing or null fields (X2D dual-nozzle layout, no AMS): page and alerts must not crash.
- ntfy outage or bad topic: watcher keeps running and retries later, logging without secrets.

---

### Task 1: Project scaffold and config

**Files:**
- Create: `pyproject.toml`, `.gitignore` entries, `config.example.toml`, `src/bambuwatch/__init__.py`, `src/bambuwatch/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `@dataclass Config(printer_ip: str, serial: str, access_code: str, ntfy_topic: str, ntfy_server: str = "https://ntfy.sh", web_port: int = 8080)`; `load_config(path: Path) -> Config`, raising `ConfigError` (message names the missing key, never the secret values).

- [ ] **Step 1:** Write `test_load_config_reads_all_keys`, `test_missing_key_raises_config_error_naming_key`, and `test_error_message_does_not_contain_access_code`.
- [ ] **Step 2:** Run `pytest tests/test_config.py -v`. Expected: FAIL (module missing).
- [ ] **Step 3:** Implement `load_config` in `config.py` using `tomllib`. Add `config.toml` to `.gitignore`; ship `config.example.toml` with placeholder values and a comment telling the user to use a long random ntfy topic.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit `feat: project scaffold and config loader`.

### Task 2: Status model and report merging

**Files:**
- Create: `src/bambuwatch/status.py`
- Test: `tests/test_status.py`, `tests/fixtures/report_single_nozzle.json`

**Interfaces:**
- Produces: `@dataclass Status` with fields `state` (`IDLE|RUNNING|PAUSE|FINISH|FAILED|UNKNOWN`), `job_name`, `percent`, `remaining_min`, `layer`, `total_layers`, `temps: dict[str, tuple[float|None, float|None]]` (keys such as `nozzle`, `nozzle2`, `bed`, `chamber`; value is current, target), `errors: list[str]`, `ams: list[dict]`, `updated_at: float|None`; `merge_report(prev: Status, raw: dict, now: float) -> Status`.
- Field mapping for the single-nozzle layout: `gcode_state`, `subtask_name`, `mc_percent`, `mc_remaining_time`, `layer_num`, `total_layer_num`, `nozzle_temper`/`nozzle_target_temper`, `bed_temper`/`bed_target_temper`, `chamber_temper`, `print_error`, `hms`.

- [ ] **Step 1:** Write `test_merge_updates_known_fields`, `test_partial_report_keeps_previous_values`, `test_unknown_state_maps_to_unknown`, `test_missing_fields_do_not_raise`, using the fixture.
- [ ] **Step 2:** Run `pytest tests/test_status.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `merge_report`: copy `prev`, overwrite only fields present in `raw["print"]`. The X2D is dual-nozzle and its field layout is unverified. Add a clearly marked mapping function per layout, and extend it in Task 5 once a real capture exists.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit `feat: status model with partial-report merging`.

### Task 3: Alert engine

**Files:**
- Create: `src/bambuwatch/alerts.py`
- Test: `tests/test_alerts.py`

**Interfaces:**
- Consumes: `Status` from Task 2.
- Produces: `@dataclass Alert(kind: str, title: str, body: str, priority: int)` and `class AlertEngine` with `update(status: Status) -> list[Alert]`. `kind` is one of `finished|failed|attention|milestone|offline|online`.

- [ ] **Step 1:** Write tests: `test_finish_alert_includes_job_name`, `test_failed_alert_includes_error_code`, `test_pause_alerts_once`, `test_milestones_fire_once_each_at_25_50_75`, `test_milestones_reset_on_new_print`, `test_no_alert_on_first_status_seen_while_already_running`, `test_stale_status_alerts_offline_once_then_online_on_recovery`.
- [ ] **Step 2:** Run `pytest tests/test_alerts.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `AlertEngine` by comparing the last seen state with the new one, tracking fired milestones for the current job, and treating a status older than 120s as offline. Failed and attention alerts use ntfy priority 4, others 3.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit `feat: alert engine`.

### Task 4: ntfy notifier

**Files:**
- Create: `src/bambuwatch/notify.py`
- Test: `tests/test_notify.py`

**Interfaces:**
- Consumes: `Alert`, `Config`.
- Produces: `send(alert: Alert, cfg: Config, session=requests) -> bool`. Returns False on any failure and never raises.

- [ ] **Step 1:** Write `test_posts_to_topic_url_with_title_and_priority_headers`, `test_returns_false_on_http_error_without_raising`, `test_returns_false_on_network_exception`, `test_log_output_never_contains_topic` (use a fake session and `caplog`).
- [ ] **Step 2:** Run `pytest tests/test_notify.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `send` as `POST {ntfy_server}/{topic}` with body, `Title` and `Priority` headers, a 10s timeout, and logging of status only.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit `feat: ntfy notifier`.

### Task 5: MQTT client and `probe` command (real-printer checkpoint)

**Files:**
- Create: `src/bambuwatch/mqtt.py`, `src/bambuwatch/__main__.py` (the `probe` subcommand only)
- Test: `tests/test_mqtt.py`

**Interfaces:**
- Consumes: `Config`.
- Produces: `class PrinterClient(cfg: Config, on_report: Callable[[dict], None])` with `start()` and `stop()`. It connects with TLS and no cert verification, subscribes to the report topic, publishes `{"pushing": {"sequence_id": "0", "command": "pushall"}}` to `device/<serial>/request` on connect, and reconnects with backoff. Command: `python -m bambuwatch probe` prints raw reports to stdout with the access code redacted.

- [ ] **Step 1:** Write `test_on_connect_subscribes_and_requests_pushall` and `test_message_json_is_passed_to_callback`, and `test_bad_json_is_ignored`, using a fake paho client.
- [ ] **Step 2:** Run `pytest tests/test_mqtt.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `PrinterClient` on `paho.mqtt.client.Client` (callback API v2) with `tls_set` and `tls_insecure_set(True)`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5 (needs the user):** User fills `config.toml` and runs `python -m bambuwatch probe` on the PC while the printer is in cloud mode. Pass: report JSON appears. Fail: connection refused or auth error, so fall back to the cloud-feed approach from the spec's open risk and stop for a decision.
- [ ] **Step 6:** Save the captured payload (secrets removed) to `tests/fixtures/report_x2d.json`, add a test asserting `merge_report` maps its dual-nozzle temps, and extend `status.py` until it passes.
- [ ] **Step 7:** Commit `feat: MQTT client, probe command and X2D payload mapping`.

### Task 6: Status web page

**Files:**
- Create: `src/bambuwatch/web.py`
- Test: `tests/test_web.py`

**Interfaces:**
- Consumes: `Status`.
- Produces: `create_app(get_status: Callable[[], Status]) -> Flask` with `GET /` (HTML, auto-refresh every 10s, large type for a small screen) and `GET /api/status` (JSON).

- [ ] **Step 1:** Write `test_api_status_returns_progress_and_temps`, `test_page_shows_stale_banner_when_updated_at_old`, `test_page_renders_with_all_fields_none`, `test_page_has_no_forms_or_control_endpoints`.
- [ ] **Step 2:** Run `pytest tests/test_web.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `create_app` with a single inline template, so there is no static assets folder.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit `feat: status web page`.

### Task 7: Runner, Windows autostart and docs

**Files:**
- Modify: `src/bambuwatch/__main__.py` (add the `run` subcommand)
- Create: `scripts/install-autostart.ps1`, `docs/bambu-watch-setup.md`
- Test: `tests/test_main.py`

**Interfaces:**
- Consumes: `load_config`, `PrinterClient`, `merge_report`, `AlertEngine`, `send`, `create_app`.
- Produces: `python -m bambuwatch run` starts the MQTT client, a thread that sends alerts, and the web server. A staleness check ticks every 30s so offline alerts fire.

- [ ] **Step 1:** Write `test_report_flows_through_to_alert_and_status` (fake client, fake sender) and `test_notify_failure_does_not_stop_the_loop`.
- [ ] **Step 2:** Run `pytest tests/test_main.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `run`, with a shared lock around the current `Status`.
- [ ] **Step 4:** Write `install-autostart.ps1` to register a Task Scheduler task "BambuWatch" that runs `python -m bambuwatch run` at logon and restarts on failure. Write the setup doc covering: finding the printer IP, serial and access code on the printer screen; ntfy app install and a long random topic; Tailscale on PC and iPhone; and building an iPhone Shortcut that opens `http://<tailscale-name>:8080` and adding it to the Watch.
- [ ] **Step 5:** Run `pytest -v`. Expected: all PASS. Then run `python -m bambuwatch run` against the printer and confirm the page loads and a test alert reaches the Watch.
- [ ] **Step 6:** Commit `feat: runner, autostart script and setup guide`.

## Self-review notes

- Spec coverage: alerts (Tasks 3, 4), status page (6), Tailscale and Shortcut (7 docs), Windows service (7), read-only and cloud-mode constraints (Global Constraints, Task 5), open-risk fallback (Task 5 Step 5).
- Names are consistent across tasks: `Status`, `merge_report`, `Alert`, `AlertEngine.update`, `send`, `PrinterClient`, `create_app`, `Config`.
- The one unknown, the X2D's dual-nozzle field layout, is handled in Task 5 Steps 5-6 against a real capture.
