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
    # Live minOrders says 500000 rial; the owner-approved documented floor is 3,000,000. The stricter wins.
    assert registry.get("BTCIRT").min_notional == Decimal("3000000")
