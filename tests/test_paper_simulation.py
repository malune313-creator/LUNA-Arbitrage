"""Tests for the SYNTHETIC paper simulation (tools/paper_simulation/run_simulation.py).

They check the mechanics only: determinism, the minimum-notional blocking under default caps,
that the gated run can only remove routes, and that the gates reject for the stated reasons.
No result here is a profit or market claim.
"""
import importlib.util
import sys
import tempfile
from decimal import Decimal as D
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parents[1] / "tools" / "paper_simulation" / "run_simulation.py"
_spec = importlib.util.spec_from_file_location("run_simulation", _PATH)
sim = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = sim
_spec.loader.exec_module(sim)

START = 1_800_000_000_000
OVERRIDE = {"max_trade_irt": D("30000000"), "max_trade_usdt": D("50")}


def _run(gated, caps, snapshots=150, vol=6.0, seed=7):
    clock = {"now": START}
    snaps = sim.build_snapshots(snapshots, seed, START, 5000, 0.85, vol)
    with tempfile.TemporaryDirectory() as d:
        return sim.run(snaps, Path(d), gated=gated, clock=clock, caps=caps)


def test_default_caps_block_every_trade_on_the_minimum_notional():
    # The per-trade cap (10 USDT) is below the strict USDT minimum (11 USDT), so nothing can be sized.
    result = _run(None, {})
    assert result["trades_applied"] == 0


def test_override_caps_allow_trades_and_the_gate_only_removes_them():
    base = _run(None, OVERRIDE)
    gated = _run(sim.Gates(sim.MAX_SLIPPAGE_BPS, sim.MAX_REPEATS_PER_ROUTE, sim.RECURRENCE_COOLDOWN_MS), OVERRIDE)
    assert base["trades_applied"] > 0
    assert gated["trades_applied"] <= base["trades_applied"]
    assert gated["gate_rejections_added"].get("SLIPPAGE_LIMIT", 0) > 0


def test_identical_seed_gives_identical_results():
    a = _run(None, OVERRIDE, snapshots=60, seed=3)
    b = _run(None, OVERRIDE, snapshots=60, seed=3)
    assert a == b


def test_slippage_gate_rejects_above_threshold_and_accepts_below():
    gate = sim.Gates(D("10"), 3, 60_000)
    book = sim.build_snapshots(1, 1, START, 5000, 1.0, 0.0)
    _, books = next(iter(book))
    btc = books["BTCIRT"]
    tiny = D("0.000001")
    assert gate.check(_Route([("BTCIRT", "ask", tiny)]), books, START) is None
    # A quantity larger than the visible depth must be rejected, never guessed.
    too_big = sum((l.quantity for l in btc.asks), D("0")) * 10
    assert gate.check(_Route([("BTCIRT", "ask", too_big)]), books, START) == "INSUFFICIENT_DEPTH_FOR_SLIPPAGE"


def test_recurrence_limits_repeats_and_cooldown():
    gate = sim.Gates(D("10"), 2, 60_000)
    _, books = next(iter(sim.build_snapshots(1, 1, START, 5000, 1.0, 0.0)))
    route = _Route([("BTCIRT", "ask", D("0.000001"))], route_id="R")
    gate.note_completions([{"route_id": "R"}], START)
    assert gate.check(route, books, START + 1000) == "RECURRENCE_COOLDOWN"
    assert gate.check(route, books, START + 61_000) is None
    gate.note_completions([{"route_id": "R"}], START + 61_000)
    assert gate.check(route, books, START + 200_000) == "REPEAT_LIMIT"


def test_simulation_rules_are_synthetic_and_not_read_from_disk():
    assert set(sim.SYNTHETIC_RULES) == {"BTCIRT", "BTCUSDT", "USDTIRT", "ETHIRT", "ETHUSDT", "ADAIRT", "ADAUSDT"}
    assert sim.SIMULATION_LABEL.startswith("SYNTHETIC")


class _Route:
    def __init__(self, leg_fills, route_id="X"):
        self.leg_fills = tuple(leg_fills)
        self.route_id = route_id
