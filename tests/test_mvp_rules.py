import json
from decimal import Decimal as D

from luna.cycles import find_cycles
from luna.graph_builder import build_conversion_edges
from luna.market_constraints import MarketConstraints
from luna.mvp.feed import markets_for
from luna.mvp.rules import load_verified_rules
from luna.orderbook import Level, OrderBook


def _book(symbol):
    return OrderBook(symbol, (Level(D("2"), D("1")),), (Level(D("3"), D("1")),), 1, 1)


def _doc(path, **overrides):
    item = {"symbol": "BTCIRT", "tick_size": "1", "step_size": "0.000001", "min_quantity": "0.000001",
            "min_notional": "3000000", "source": "test fixture: order-form screenshot 2026-11-27",
            "verification": {"tick_size": "OPERATOR_CONFIRMED", "step_size": "OPERATOR_CONFIRMED",
                             "min_quantity": "OPERATOR_CONFIRMED", "min_notional": "OFFICIAL_DOCUMENTED"}}
    item.update(overrides)
    path.write_text(json.dumps({"markets": [item]}), encoding="utf-8")
    return path


def test_no_rules_file_means_nothing_is_executable(tmp_path):
    assert load_verified_rules(None) == {}
    markets, constraints = markets_for({"BTCIRT": _book("BTCIRT")}, D("0.0025"), D("0.0013"), {})
    assert markets == {} and constraints == {}


def test_fully_verified_market_is_loaded(tmp_path):
    rules = load_verified_rules(_doc(tmp_path / "r.json"))
    assert rules["BTCIRT"] == MarketConstraints(D("1"), D("0.000001"), D("0.000001"), D("3000000"))


def test_malformed_rule_rows_do_not_block_valid_rows(tmp_path):
    path = _doc(tmp_path / "r.json")
    valid, = json.loads(path.read_text(encoding="utf-8"))["markets"]
    path.write_text(json.dumps({"markets": [
        None, {**valid, "symbol": []}, {**valid, "verification": True},
        {**valid, "verification": {**valid["verification"], "tick_size": []}}, valid,
    ]}), encoding="utf-8")
    assert set(load_verified_rules(path)) == {"BTCIRT"}


def test_unknown_tick_or_step_blocks_the_market(tmp_path):
    assert load_verified_rules(_doc(tmp_path / "a.json", tick_size=None)) == {}
    assert load_verified_rules(_doc(tmp_path / "b.json", step_size=None)) == {}


def test_unverified_status_blocks_the_market(tmp_path):
    bad = {"tick_size": "UNKNOWN", "step_size": "OPERATOR_CONFIRMED",
           "min_quantity": "OPERATOR_CONFIRMED", "min_notional": "OFFICIAL_DOCUMENTED"}
    assert load_verified_rules(_doc(tmp_path / "c.json", verification=bad)) == {}


def test_precision_is_never_used_as_tick(tmp_path):
    # A precision-like value (decimal places) must not be accepted in place of a tick.
    assert load_verified_rules(_doc(tmp_path / "d.json", tick_size="10", step_size="0.000001")) != {}
    bad_zero = _doc(tmp_path / "e.json", step_size="0")
    assert load_verified_rules(bad_zero) == {}


def test_invalid_numbers_are_rejected(tmp_path):
    assert load_verified_rules(_doc(tmp_path / "f.json", tick_size="abc")) == {}
    assert load_verified_rules(_doc(tmp_path / "g.json", min_notional="NaN")) == {}


def test_only_verified_symbols_pass_markets_for(tmp_path):
    rules = load_verified_rules(_doc(tmp_path / "h.json"))
    books = {"BTCIRT": _book("BTCIRT"), "BTCUSDT": _book("BTCUSDT")}
    markets, constraints = markets_for(books, D("0.0025"), D("0.0013"), rules)
    assert set(markets) == {"BTCIRT"} and set(constraints) == {"BTCIRT"}


def test_market_without_a_source_is_excluded(tmp_path):
    assert load_verified_rules(_doc(tmp_path / "s1.json", source=None)) == {}
    assert load_verified_rules(_doc(tmp_path / "s2.json", source="   ")) == {}
    item = {"symbol": "BTCIRT", "tick_size": "1", "step_size": "0.000001", "min_quantity": "0.000001",
            "min_notional": "3000000",
            "verification": {"tick_size": "OPERATOR_CONFIRMED", "step_size": "OPERATOR_CONFIRMED",
                             "min_quantity": "OPERATOR_CONFIRMED", "min_notional": "OFFICIAL_DOCUMENTED"}}
    (tmp_path / "s3.json").write_text(json.dumps({"markets": [item]}), encoding="utf-8")
    assert load_verified_rules(tmp_path / "s3.json") == {}


def test_reference_cycle_requires_activated_rules_with_evidence_for_every_market(tmp_path):
    path = _doc(tmp_path / "r.json")
    fixture, = json.loads(path.read_text(encoding="utf-8"))["markets"]
    symbols = ("BTCUSDT", "BTCIRT", "USDTIRT")
    rows = [
        {**fixture, "symbol": symbol, "verification": {
            **fixture["verification"], "min_quantity": "VALUE_BASED_MINIMUM",
        }}
        for symbol in symbols
    ]
    doc = {"markets": rows}
    books = {symbol: _book(symbol) for symbol in symbols}
    path.write_text(json.dumps(doc), encoding="utf-8")
    assert load_verified_rules(path) == {}

    doc["owner_activation"] = {"approved_by": "test fixture", "approved_on": "2026-12-01"}
    path.write_text(json.dumps(doc), encoding="utf-8")
    markets, _ = markets_for(books, D("0.0025"), D("0.0013"), load_verified_rules(path))
    assert set(markets) == set(symbols)
    cycles = find_cycles(build_conversion_edges(markets.values()), min_legs=3, max_legs=3, starts={"USDT"})
    assert any(tuple(edge.market for edge in route.edges) == symbols for route in cycles)

    rows[2] = {**rows[2], "source": ""}
    path.write_text(json.dumps(doc), encoding="utf-8")
    markets, _ = markets_for(books, D("0.0025"), D("0.0013"), load_verified_rules(path))
    assert set(markets) == {"BTCUSDT", "BTCIRT"}
    assert not find_cycles(build_conversion_edges(markets.values()), min_legs=3, max_legs=3, starts={"USDT"})
