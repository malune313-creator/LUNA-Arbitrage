"""Paper ledger (E2): simulated balances, realized PnL, persistence. No exchange calls."""
import json
from decimal import Decimal as D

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
