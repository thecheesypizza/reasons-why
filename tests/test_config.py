from pathlib import Path

import pytest

from bambuwatch.config import Config, ConfigError, load_config

FULL = '''printer_ip = "10.0.0.5"
serial = "SER123"
access_code = "SECRETCODE"
ntfy_topic = "topic-xyz"
ntfy_server = "https://ntfy.example"
web_port = 9000
'''


def write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "config.toml"
    p.write_text(text)
    return p


def test_load_config_reads_all_keys(tmp_path):
    cfg = load_config(write(tmp_path, FULL))
    assert cfg == Config("10.0.0.5", "SER123", "SECRETCODE", "topic-xyz", "https://ntfy.example", 9000)


def test_load_config_defaults(tmp_path):
    text = "\n".join(l for l in FULL.splitlines() if not l.startswith(("ntfy_server", "web_port")))
    cfg = load_config(write(tmp_path, text))
    assert cfg.ntfy_server == "https://ntfy.sh" and cfg.web_port == 8080


def test_missing_key_raises_config_error_naming_key(tmp_path):
    text = "\n".join(l for l in FULL.splitlines() if not l.startswith("serial"))
    with pytest.raises(ConfigError, match="serial"):
        load_config(write(tmp_path, text))


def test_error_message_does_not_contain_access_code(tmp_path):
    text = "\n".join(l for l in FULL.splitlines() if not l.startswith("serial"))
    with pytest.raises(ConfigError) as e:
        load_config(write(tmp_path, text))
    assert "SECRETCODE" not in str(e.value) and "topic-xyz" not in str(e.value)
