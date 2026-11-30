import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "nobitex_market_rules"))
import extract  # noqa: E402

# SYNTHETIC fixture shaped like the documented /v2/options example. Not live exchange data.
SYNTHETIC = {"status": "ok", "nobitex": {
    "activeCurrencies": ["btc", "rls", "usdt"],
    "amountPrecisions": {"BTCIRT": "0.000001", "BTCUSDT": "0.000001", "ETHBTC": "0.0001"},
    "pricePrecisions": {"BTCIRT": "10", "BTCUSDT": "0.01", "ETHBTC": "0.00001"},
    "minOrders": {"rls": "3000000", "usdt": "11"}}}


def test_tick_and_step_stay_unknown_and_precisions_are_kept():
    doc = extract.build_rules(SYNTHETIC, observed_at="2026-11-22T00:00:00+00:00")
    by = {m["symbol"]: m for m in doc["markets"]}
    irt = by["BTCIRT"]
    assert irt["tick_size"] is None and irt["step_size"] is None and irt["min_quantity"] is None
    assert irt["price_precision"] == "10" and irt["amount_precision"] == "0.000001"
    assert irt["verification"]["tick_size"] == "UNKNOWN"
    assert irt["min_notional"] == "3000000" and irt["min_notional_unit"] == "rial"
    assert by["BTCUSDT"]["min_notional_unit"] == "usdt"


def test_non_hub_quotes_are_skipped_not_guessed():
    doc = extract.build_rules(SYNTHETIC)
    assert "ETHBTC" in doc["skipped_non_hub_symbols"]
    assert all(m["symbol"] != "ETHBTC" for m in doc["markets"])


def test_no_market_is_eligible_while_rules_are_unknown():
    assert extract.build_rules(SYNTHETIC)["eligible_markets"] == []


def test_invalid_payload_rejected():
    with pytest.raises(ValueError):
        extract.build_rules({"status": "failed"})
