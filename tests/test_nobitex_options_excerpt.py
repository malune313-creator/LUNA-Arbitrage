"""Regression on the owner-supplied public /v2/options excerpt (2026-11-27).

Pins what the real response must produce: the seven in-scope symbols, the base fee tiers, and
tick/step/min quantity staying None. A change in the excerpt or in the readers fails here.
"""
import json
from decimal import Decimal
from pathlib import Path

from luna.mvp.exchange_snapshot import parse_rules_snapshot, fee_mismatches
from luna.nobitex_options import parse_nobitex_options

FIXTURE = Path(__file__).resolve().parent.parent / "analysis/nobitex_options/nobitex_options_excerpt_2026-11-27.json"
IN_SCOPE = {"BTCIRT", "BTCUSDT", "ETHIRT", "ETHUSDT", "ADAIRT", "ADAUSDT", "USDTIRT"}


def _doc():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_snapshot_has_exactly_the_in_scope_symbols_with_unknown_constraints():
    snap = parse_rules_snapshot(_doc(), endpoint="https://apiv2.nobitex.ir/v2/options", fetched_at_ms=1795000000000)
    assert set(snap.markets) == IN_SCOPE
    for market in snap.markets.values():
        assert market.price_tick is None
        assert market.quantity_step is None
        assert market.min_quantity is None


def test_base_fee_tiers_agree_with_configuration():
    snap = parse_rules_snapshot(_doc(), endpoint="https://apiv2.nobitex.ir/v2/options", fetched_at_ms=1795000000000)
    assert fee_mismatches(snap, taker_irt=Decimal("0.0025"), taker_usdt=Decimal("0.0013")) == []


def test_options_parser_reads_the_same_excerpt_without_eligible_markets():
    doc = _doc()
    registry = parse_nobitex_options(
        doc,
        {"BTCIRT": ("BTC", "IRT"), "BTCUSDT": ("BTC", "USDT"), "ETHIRT": ("ETH", "IRT"),
         "ETHUSDT": ("ETH", "USDT"), "ADAIRT": ("ADA", "IRT"), "ADAUSDT": ("ADA", "USDT"),
         "USDTIRT": ("USDT", "IRT")},
        {"BTC": "btc", "ETH": "eth", "ADA": "ada", "USDT": "usdt", "IRT": "rls"},
    )
    assert registry.eligible() == ()
    # Owner decision 2026-11-27: live minOrders (500000 rial) is the minimum order value.
    assert registry.get("BTCIRT").min_notional == Decimal("500000")


def test_owner_rules_document_writes_precision_as_step_and_tick_and_keeps_min_quantity_unknown():
    from luna.mvp.exchange_snapshot import build_owner_rules_document
    from luna.mvp.rules import load_verified_rules
    snap = parse_rules_snapshot(_doc(), endpoint="https://apiv2.nobitex.ir/v2/options", fetched_at_ms=1795000000000)
    doc = build_owner_rules_document(snap, decision_id="OWNER-2026-11-27",
                                     source="owner statement on the public /v2/options response",
                                     symbols=sorted(IN_SCOPE))
    rows = {m["symbol"]: m for m in doc["markets"]}
    assert rows["BTCIRT"]["step_size"] == "0.000001" and rows["BTCIRT"]["tick_size"] == "10"
    assert rows["BTCIRT"]["min_quantity"] is None
    assert rows["BTCIRT"]["min_notional"] == "500000"
    assert rows["USDTIRT"]["min_notional"] == "500000"
    assert rows["BTCUSDT"]["min_notional"] == "0.5"
    assert rows["BTCIRT"]["verification"]["min_quantity"] == "UNKNOWN"


def test_owner_rules_document_keeps_every_market_out_of_the_executable_set(tmp_path):
    import json as _json
    from luna.mvp.exchange_snapshot import build_owner_rules_document
    from luna.mvp.rules import load_verified_rules
    snap = parse_rules_snapshot(_doc(), endpoint="https://apiv2.nobitex.ir/v2/options", fetched_at_ms=1795000000000)
    doc = build_owner_rules_document(snap, decision_id="OWNER-2026-11-27", source="owner statement",
                                     symbols=sorted(IN_SCOPE))
    path = tmp_path / "rules.json"
    path.write_text(_json.dumps(doc), encoding="utf-8")
    assert load_verified_rules(path) == {}


def test_owner_rules_document_refuses_unknown_symbol_and_missing_decision():
    import pytest as _pytest
    from luna.mvp.exchange_snapshot import SnapshotError, build_owner_rules_document
    snap = parse_rules_snapshot(_doc(), endpoint="https://apiv2.nobitex.ir/v2/options", fetched_at_ms=1795000000000)
    with _pytest.raises(SnapshotError, match="precision missing"):
        build_owner_rules_document(snap, decision_id="D", source="s", symbols=["DOGEIRT"])
    with _pytest.raises(SnapshotError, match="required"):
        build_owner_rules_document(snap, decision_id=" ", source="s", symbols=["BTCIRT"])


def test_value_based_draft_is_written_but_never_activated(tmp_path):
    from luna.mvp.exchange_snapshot import build_owner_rules_document, load_snapshot
    from luna.mvp.rules import load_verified_rules
    import json as _json
    snap = load_snapshot(Path(__file__).resolve().parents[1] / "analysis" / "nobitex_options" / "snapshot_2026-11-27.json")
    doc = build_owner_rules_document(snap, decision_id="DRAFT-DECISION-8", source="draft test",
                                     symbols=["BTCIRT"], min_quantity_mode="VALUE_BASED_MINIMUM")
    assert doc["markets"][0]["verification"]["min_quantity"] == "VALUE_BASED_MINIMUM"
    assert "owner_activation" not in doc
    p = tmp_path / "draft.json"
    p.write_text(_json.dumps(doc), encoding="utf-8")
    assert load_verified_rules(p) == {}


def test_unknown_min_quantity_mode_is_refused():
    import pytest
    from luna.mvp.exchange_snapshot import SnapshotError, build_owner_rules_document, load_snapshot
    snap = load_snapshot(Path(__file__).resolve().parents[1] / "analysis" / "nobitex_options" / "snapshot_2026-11-27.json")
    with pytest.raises(SnapshotError):
        build_owner_rules_document(snap, decision_id="X", source="s", symbols=["BTCIRT"],
                                   min_quantity_mode="DERIVED_FROM_MIN_NOTIONAL")
