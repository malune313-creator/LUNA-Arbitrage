"""SIMULATED-RULES paper service: real public feed, synthetic market rules, separate ledger.

Runs the LUNA paper path (LunaService) on the live public Nobitex feed, with the SYNTHETIC rules from
run_simulation.py, plus the slippage and recurrence gates. It is a separate process with its own state
directory. It never reads or writes the live service's rules file, state or configuration.

Every status it publishes says the rules are SIMULATED and that no market is executable on the live
service. Its ledger is not a profit record: the rules are invented, the gates use simulation values, and
the trade caps are overridden. Results must be reported as simulation output only.

This script reads no environment variables. The start command passes the port and the dashboard token.
Usage: python tools/paper_simulation/render_sim.py --state-dir DIR --port PORT --dashboard-token TOKEN
"""
from __future__ import annotations

import argparse
import sys
import threading
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import run_simulation as sim  # noqa: E402  (synthetic rules, gates, labels)

import luna.mvp.service as service_mod  # noqa: E402
from luna.mvp.config import MvpConfig  # noqa: E402
from luna.mvp.service import LunaService, _atomic_json  # noqa: E402
from luna.mvp.web import make_server  # noqa: E402

SIM_LABELS = {"mode": "SIMULATED RULES", "rules": "invented for simulation", "live": "not executable on the live service"}
SIM_REASON = ("SIMULATED RULES: tick, step, minimum quantity and the slippage and recurrence limits are "
              "invented simulation inputs. Nothing here is a Nobitex rule or a profit record.")


def install_gates(gates: "sim.Gates") -> None:
    """Route every hunt through the slippage and recurrence filter. Only this process is affected."""
    original = service_mod.run_paper_hunt

    def gated_hunt(markets, books, constraints, feed_gate, **kw):
        report = original(markets, books, constraints, feed_gate, **kw)
        kept, rejected = [], dict(report.gate_rejections)
        for r in report.routes:
            why = gates.check(r, books, kw["now_ms"])
            if why is None:
                kept.append(r)
            else:
                gates.rejected[why] = gates.rejected.get(why, 0) + 1
        return service_mod.HuntReport(report.ts, tuple(kept), rejected, dict(report.diagnostics))

    service_mod.run_paper_hunt = gated_hunt


class SimService(LunaService):
    """LunaService with synthetic rules, labelled status, and recurrence bookkeeping."""

    def __init__(self, cfg: MvpConfig, gates: "sim.Gates") -> None:
        super().__init__(cfg, rules=dict(sim.SYNTHETIC_RULES))
        self._gates = gates
        self._seen_trades = len(self.ledger.trades)

    def step_books(self, books, received_ms):
        out = super().step_books(books, received_ms)
        new = self.ledger.trades[self._seen_trades:]
        self._seen_trades = len(self.ledger.trades)
        self._gates.note_completions(new, received_ms)
        return out

    def _publish_status(self) -> dict:
        doc = super()._publish_status()
        doc["labels"] = SIM_LABELS
        doc["execution_blocked_reason"] = SIM_REASON
        doc["simulation"] = {"gate_rejections_total": dict(self._gates.rejected),
                             "max_slippage_bps": str(sim.MAX_SLIPPAGE_BPS),
                             "max_repeats_per_route": sim.MAX_REPEATS_PER_ROUTE,
                             "recurrence_cooldown_ms": sim.RECURRENCE_COOLDOWN_MS}
        _atomic_json(self.cfg.status_path, doc)
        return doc


def run_poller(cfg: MvpConfig, gates: "sim.Gates", server) -> None:
    # The service (SQLite halt store) must be created on the thread that uses it, as in luna.mvp.__main__.
    svc = SimService(cfg, gates)
    svc.start_ws()
    try:
        svc.run()
    except BaseException as exc:  # noqa: BLE001 - any poller death stops the process so the host restarts it
        print(f"poller stopped: {type(exc).__name__}: {exc}", file=sys.stderr)
        server.shutdown()
    finally:
        svc.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=sim.SIMULATION_LABEL)
    ap.add_argument("--state-dir", required=True, type=Path)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", required=True, type=int)
    ap.add_argument("--dashboard-token", required=True)
    ap.add_argument("--feed-mode", choices=("rest", "ws"), default="ws")
    ap.add_argument("--poll-seconds", default="5")
    ap.add_argument("--max-trade-irt", default="30000000")
    ap.add_argument("--max-trade-usdt", default="50")
    args = ap.parse_args(argv)

    cfg = MvpConfig(
        state_dir=args.state_dir,
        dashboard_host=args.host,
        dashboard_port=args.port,
        dashboard_token=args.dashboard_token,
        feed_mode=args.feed_mode,
        poll_seconds=Decimal(args.poll_seconds),
        max_trade_irt=Decimal(args.max_trade_irt),
        max_trade_usdt=Decimal(args.max_trade_usdt),
    )
    gates = sim.Gates(sim.MAX_SLIPPAGE_BPS, sim.MAX_REPEATS_PER_ROUTE, sim.RECURRENCE_COOLDOWN_MS)
    install_gates(gates)
    server = make_server(cfg)
    print(sim.SIMULATION_LABEL, flush=True)
    print(f"simulated-rules dashboard on {args.host}:{args.port} (read-only)", flush=True)
    threading.Thread(target=run_poller, args=(cfg, gates, server), daemon=True, name="luna-sim-poller").start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
