import argparse
import logging
import sys
import time
from pathlib import Path

from bambuwatch.config import ConfigError, load_config
from bambuwatch.mqtt import PrinterClient, format_report


def cmd_probe(args) -> int:
    cfg = load_config(Path(args.config))
    print(f"Connecting to {cfg.printer_ip}:8883 ... (Ctrl-C to stop)", file=sys.stderr)
    client = PrinterClient(cfg, lambda raw: print(format_report(raw, cfg), flush=True))
    client.start()
    try:
        time.sleep(args.seconds) if args.seconds else time.sleep(10**9)
    except KeyboardInterrupt:
        pass
    finally:
        client.stop()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bambuwatch")
    parser.add_argument("--config", default="config.toml")
    sub = parser.add_subparsers(dest="command", required=True)
    probe = sub.add_parser("probe", help="print raw printer reports to check the connection")
    probe.add_argument("--seconds", type=int, default=0, help="stop after N seconds (default: until Ctrl-C)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        if args.command == "probe":
            return cmd_probe(args)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
