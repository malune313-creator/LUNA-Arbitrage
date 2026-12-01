"""CLI: python -m luna.mvp {run,serve,status,reset-halt}. Configuration comes from LUNA_* environment variables."""
from __future__ import annotations

import argparse
import json
import os
import sys

from luna.mvp.config import ConfigError, MvpConfig
from luna.mvp.service import LunaService
from luna.mvp.web import make_server
from luna.risk_controls import HaltStore


def _load_records(path: str):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)


def cmd_run(cfg: MvpConfig, args) -> int:
    svc = LunaService(cfg)
    try:
        if args.replay:
            status: dict = {}
            for status in svc.replay(_load_records(args.replay)):
                pass
            print(json.dumps({"replayed": True, "status": status.get("status"),
                              "trades_total": status.get("trades_total")}))
        else:
            svc.run(cycles=args.cycles)
    except KeyboardInterrupt:
        pass
    finally:
        svc.close()
    return 0


def cmd_serve(cfg: MvpConfig, args) -> int:
    server = make_server(cfg)
    print(f"dashboard on http://{cfg.dashboard_host}:{cfg.dashboard_port} (read-only)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def cmd_all(cfg: MvpConfig, args) -> int:
    """Poller and dashboard in one process (for hosts without background workers or disks).

    If the poller thread dies, the server is shut down so the host restarts the process.
    """
    import threading

    server = make_server(cfg)
    failure: list[BaseException] = []

    def poll_loop() -> None:
        # The service (SQLite halt store) must be created on the thread that uses it.
        try:
            svc = LunaService(cfg)
            try:
                svc.start_ws()
                svc.run()
            finally:
                svc.close()
        except BaseException as exc:  # noqa: BLE001 - any poller death must stop the process
            failure.append(exc)
            server.shutdown()

    threading.Thread(target=poll_loop, daemon=True, name="luna-poller").start()
    print(f"poller and dashboard on {cfg.dashboard_host}:{server.server_address[1]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    if failure:
        print(f"poller stopped: {type(failure[0]).__name__}: {failure[0]}", file=sys.stderr)
        return 1
    return 0


def cmd_status(cfg: MvpConfig, args) -> int:
    if not cfg.status_path.exists():
        print("no status yet")
        return 1
    print(cfg.status_path.read_text(encoding="utf-8"))
    return 0


def cmd_reset_halt(cfg: MvpConfig, args) -> int:
    store = HaltStore(cfg.halts_path)
    try:
        store.reset(args.operator)
    finally:
        store.close()
    print("halt reset by " + args.operator + "; trading resumes on the next snapshot if no other rule blocks it")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m luna.mvp", description="LUNA MVP (paper only).")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run", help="poll the public feed (or replay a recording) and paper-trade")
    p_run.add_argument("--replay", help="JSONL recording with received_ms and payload per line")
    p_run.add_argument("--cycles", type=int, default=None, help="stop after N polls (default: forever)")
    sub.add_parser("serve", help="read-only dashboard")
    sub.add_parser("all", help="poller and dashboard in one process (free hosting)")
    sub.add_parser("status", help="print status.json")
    p_reset = sub.add_parser("reset-halt", help="clear a halt (operator must be named)")
    p_reset.add_argument("--operator", required=True)
    args = parser.parse_args(argv)
    try:
        cfg = MvpConfig.from_env(os.environ)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2
    handlers = {"run": cmd_run, "serve": cmd_serve, "all": cmd_all, "status": cmd_status,
                "reset-halt": cmd_reset_halt}
    return handlers[args.cmd](cfg, args)


if __name__ == "__main__":
    raise SystemExit(main())
