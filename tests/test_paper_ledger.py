"""Paper ledger (E2): simulated balances, realized PnL, persistence. No exchange calls."""
import json
from decimal import Decimal as D
from pathlib import Path
from shutil import copyfile

import pytest

from luna.discovery import PricedRoute
from luna.paper_ledger import PaperLedger
from luna.paper_config import PAPER_START_IRT_RIAL, PAPER_START_USDT


def _route(origin, amount, net, rid):
    return PricedRoute(rid, origin, (origin, "X", origin), 3, frozenset({"A", "B"}),
                       D(amount), D(amount) + D(net), D(net), D(amount) * D("2"))


def test_fresh_ledger_starts_with_paper_balances():
    led = PaperLedger.fresh()
    assert led.balance("IRT") == PAPER_START_IRT_RIAL
    assert led.balance("USDT") == PAPER_START_USDT
    assert led.realized("IRT") == D("0") and led.realized("USDT") == D("0")


def test_trade_adds_net_profit_to_its_origin_and_records_it():
    led = PaperLedger.fresh()
    led.apply(_route("IRT", "1000000", "9000", "IRT|a"), ts=10)
    assert led.balance("IRT") == PAPER_START_IRT_RIAL + D("9000")
    assert led.realized("IRT") == D("9000")
    assert led.balance("USDT") == PAPER_START_USDT
    assert led.trades[-1]["route_id"] == "IRT|a" and led.trades[-1]["ts"] == 10


def test_trade_larger_than_balance_is_rejected():
    led = PaperLedger.fresh()
    with pytest.raises(ValueError, match="insufficient"):
        led.apply(_route("USDT", "101", "1", "USDT|big"), ts=10)
    assert led.balance("USDT") == PAPER_START_USDT and led.trades == []


def test_losing_trade_reduces_balance():
    led = PaperLedger.fresh()
    led.apply(_route("USDT", "10", "-0.5", "USDT|loss"), ts=5)
    assert led.balance("USDT") == PAPER_START_USDT - D("0.5")


def test_ledger_round_trips_through_json(tmp_path):
    path = tmp_path / "ledger.json"
    led = PaperLedger.fresh()
    led.apply(_route("IRT", "500000", "4000", "IRT|a"), ts=1)
    led.save(path)
    loaded = PaperLedger.load(path)
    assert loaded.balance("IRT") == led.balance("IRT")
    assert loaded.trades == led.trades
    json.loads(path.read_text())  # valid JSON


def test_interrupted_json_save_keeps_last_committed_ledger(tmp_path, monkeypatch):
    state = tmp_path / "paper-ledger.json"
    backup = tmp_path / "restored-ledger.json"
    ledger = PaperLedger.fresh()
    first = _route("IRT", "500000", "4000", "IRT|first")
    pending = _route("IRT", "500000", "2000", "IRT|pending")
    ledger.apply(first, ts=1)
    ledger.save(state)
    committed = state.read_bytes()
    copyfile(state, backup)

    def interrupted_replace(source, target):
        assert Path(source).is_file()
        assert target == state
        raise OSError("interrupted before replacing ledger")

    ledger.apply(pending, ts=2)
    with monkeypatch.context() as patch:
        patch.setattr("luna.paper_ledger.os.replace", interrupted_replace)
        with pytest.raises(OSError, match="interrupted"):
            ledger.save(state)

    assert state.read_bytes() == committed
    restarted = PaperLedger.load(state)
    restored = PaperLedger.load(backup)
    assert restarted.trades == restored.trades
    assert [trade["route_id"] for trade in restored.trades] == ["IRT|first"]
    assert restored.balance("IRT") == PAPER_START_IRT_RIAL + D("4000")
    assert restored.realized("IRT") == D("4000")
    restored.apply(pending, ts=2)
    restored.save(backup)
    resumed = PaperLedger.load(backup)
    assert resumed.balance("IRT") == PAPER_START_IRT_RIAL + D("6000")
    assert resumed.realized("IRT") == D("6000")
    assert [trade["route_id"] for trade in resumed.trades] == ["IRT|first", "IRT|pending"]
    assert state.read_bytes() == committed


def test_plan_over_committing_an_origin_is_rejected_whole():
    led = PaperLedger.fresh()
    routes = [_route("USDT", "60", "1", "USDT|a"), _route("USDT", "60", "1", "USDT|b")]
    with pytest.raises(ValueError, match="insufficient"):
        led.apply_plan(routes, ts=5)
    assert led.balance("USDT") == PAPER_START_USDT and led.trades == []


def test_end_to_end_hunter_plan_to_ledger_on_synthetic_books():
    from decimal import Decimal as Dec
    from luna.hunter import hunt_opportunities
    from test_route_sizing import _triangle_books
    from test_discovery import constraints, markets

    plan = hunt_opportunities(
        markets(), _triangle_books(Dec("3")), constraints(),
        capital={"IRT": Dec("10000"), "USDT": Dec("36.82")},
        min_entry={"IRT": Dec("1"), "USDT": Dec("0.001")},
        max_cross_deviation=None,
    )
    led = PaperLedger.fresh()
    before = {o: led.balance(o) for o in ("IRT", "USDT")}
    led.apply_plan(plan.routes, ts=100)
    assert len(led.trades) == len(plan.routes)
    for origin in ("IRT", "USDT"):
        expected = before[origin] + sum((r.net_profit for r in plan.routes if r.origin == origin), D("0"))
        assert led.balance(origin) == expected
        assert led.realized(origin) == sum((r.net_profit for r in plan.routes if r.origin == origin), D("0"))
