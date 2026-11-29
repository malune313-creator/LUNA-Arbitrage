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
import time
import traceback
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


STALL_SECONDS = 60.0  # a poll (or the gap between polls) longer than this is reported with thread stacks
WATCH_INTERVAL_SECONDS = 15.0
HEARTBEAT_EVERY_CHECKS = 4  # one heartbeat line per 4 watchdog checks, about every minute


class PollTracker:
    """Records when each poll started and finished. Read by the watchdog thread, written by the poller."""

    def __init__(self, clock=time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._started: float | None = None
        self._finished: float | None = None
        self._in_progress = False
        self._count = 0

    def begin(self) -> None:
        with self._lock:
            self._started = self._clock()
            self._in_progress = True

    def end(self) -> None:
        with self._lock:
            self._finished = self._clock()
            self._in_progress = False
            self._count += 1

    def state(self) -> tuple:
        with self._lock:
            return (self._started, self._finished, self._in_progress, self._count)


def stall_message(now: float, state: tuple, threshold: float = STALL_SECONDS) -> str | None:
    """A reason string when the poller looks stuck, otherwise None. Pure function, no I/O."""
    started, finished, in_progress, count = state
    if in_progress and started is not None and now - started > threshold:
        return f"WATCHDOG: poll #{count + 1} in progress for {now - started:.0f}s"
    if not in_progress and finished is not None and now - finished > threshold:
        return f"WATCHDOG: no poll finished for {now - finished:.0f}s (last was #{count})"
    return None


def thread_dump() -> str:
    """Stack of every live thread, so a stall shows the exact line where it waits."""
    names = {t.ident: t.name for t in threading.enumerate()}
    parts = []
    for ident, frame in sys._current_frames().items():
        parts.append(f"--- thread {names.get(ident, ident)} ---")
        parts.append("".join(traceback.format_stack(frame)))
    return "\n".join(parts)


def watchdog_loop(tracker: PollTracker, *, interval: float = WATCH_INTERVAL_SECONDS,
                  threshold: float = STALL_SECONDS, out=sys.stderr, max_checks: int | None = None) -> None:
    """Log a heartbeat every minute and dump all thread stacks once per stall episode."""
    reported_for = None
    checks = 0
    while max_checks is None or checks < max_checks:
        time.sleep(interval)
        checks += 1
        state = tracker.state()
        if checks % HEARTBEAT_EVERY_CHECKS == 0:
            print(f"heartbeat polls={state[3]} in_progress={state[2]}", file=out, flush=True)
        message = stall_message(time.monotonic(), state, threshold)
        if message is None:
            reported_for = None
        elif reported_for != state[:2]:
            reported_for = state[:2]
            print(message, file=out, flush=True)
            print(thread_dump(), file=out, flush=True)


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

    def __init__(self, cfg: MvpConfig, gates: "sim.Gates", tracker: PollTracker | None = None) -> None:
        super().__init__(cfg, rules=dict(sim.SYNTHETIC_RULES))
        self._gates = gates
        self._tracker = tracker or PollTracker()
        self._seen_trades = len(self.ledger.trades)

    def poll(self) -> dict:
        self._tracker.begin()
        try:
            return super().poll()
        finally:
            self._tracker.end()

    def step_books(self, books, received_ms):
        out = super().step_books(books, received_ms)
        new = self.ledger.trades[self._seen_trades:]
        self._seen_trades = len(self.ledger.trades)
        self._gates.note_completions(new, received_ms)
        return out

    def _publish_status(self) -> dict:
        doc = super()._publish_status()
        doc["labels"] = SIM_LABELS
        # The simulation has rules (synthetic, labelled) and virtual capital, so it is not blocked.
        # The disclaimer stays in the note and in labels; the badge must not say BLOCKED for a paper run.
        doc["execution_blocked_reason"] = None
        doc["execution_note"] = SIM_REASON
        doc["simulation"] = {"gate_rejections_total": dict(self._gates.rejected),
                             "max_slippage_bps": str(sim.MAX_SLIPPAGE_BPS),
                             "max_repeats_per_route": sim.MAX_REPEATS_PER_ROUTE,
                             "recurrence_cooldown_ms": sim.RECURRENCE_COOLDOWN_MS}
        _atomic_json(self.cfg.status_path, doc)
        return doc


def run_poller(cfg: MvpConfig, gates: "sim.Gates", server, tracker: PollTracker | None = None) -> None:
    # The service (SQLite halt store) must be created on the thread that uses it, as in luna.mvp.__main__.
    svc = SimService(cfg, gates, tracker)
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
    tracker = PollTracker()
    threading.Thread(target=watchdog_loop, args=(tracker,), daemon=True, name="luna-sim-watchdog").start()
    threading.Thread(target=run_poller, args=(cfg, gates, server, tracker), daemon=True, name="luna-sim-poller").start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
