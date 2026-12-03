import argparse
import logging
import sys
import threading
import time
from pathlib import Path

from bambuwatch.config import ConfigError, load_config
from bambuwatch.mqtt import PrinterClient, format_report
from bambuwatch.runner import Watcher
from bambuwatch.web import create_app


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


def cmd_run(args) -> int:
    cfg = load_config(Path(args.config))
    watcher = Watcher(cfg)
    client = PrinterClient(cfg, watcher.on_report)
    stop = threading.Event()
    threading.Thread(target=watcher.run_ticker, args=(stop,), daemon=True).start()
    client.start()
    try:
        create_app(watcher.status).run(host="0.0.0.0", port=cfg.web_port, threaded=True, use_reloader=False)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        client.stop()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bambuwatch")
    parser.add_argument("--config", default="config.toml")
    sub = parser.add_subparsers(dest="command", required=True)
    probe = sub.add_parser("probe", help="print raw printer reports to check the connection")
    probe.add_argument("--seconds", type=int, default=0, help="stop after N seconds (default: until Ctrl-C)")
    run = sub.add_parser("run", help="watch the printer, send alerts and serve the status page")
    run.add_argument("--log-file", default=None, help="write logs here (needed when run without a console)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, filename=getattr(args, "log_file", None),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        if args.command == "probe":
            return cmd_probe(args)
        if args.command == "run":
            return cmd_run(args)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
