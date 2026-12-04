import tomllib
from dataclasses import dataclass
from pathlib import Path


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    printer_ip: str
    serial: str
    access_code: str
    ntfy_topic: str
    ntfy_server: str = "https://ntfy.sh"
    web_port: int = 8080


_REQUIRED = ("printer_ip", "serial", "access_code", "ntfy_topic")


def load_config(path: Path) -> Config:
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except OSError as e:
        raise ConfigError(f"cannot read config file {path}: {e.strerror}") from None
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"config file {path} is not valid TOML: {e}") from None
    for key in _REQUIRED:
        if not data.get(key):
            raise ConfigError(f"missing required config key: {key}")
    return Config(
        printer_ip=str(data["printer_ip"]),
        serial=str(data["serial"]),
        access_code=str(data["access_code"]),
        ntfy_topic=str(data["ntfy_topic"]),
        ntfy_server=str(data.get("ntfy_server", "https://ntfy.sh")),
        web_port=int(data.get("web_port", 8080)),
    )
