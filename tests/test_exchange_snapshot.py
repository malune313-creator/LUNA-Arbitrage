import json
from decimal import Decimal
from pathlib import Path

import pytest

from luna.mvp.exchange_snapshot import (
    fee_mismatches,
    RAW_UNCONFIRMED,
    UNKNOWN,
    SnapshotError,
    diff_snapshots,
    parse_rules_snapshot,
    save_snapshot,
)

ENDPOINT = "https://apiv2.nobitex.ir/v2/options"
FETCHED = 1_795_000_000_000


def _payload(**overrides):
    doc = {
        "amountPrecisions": {"BTCIRT": "0.000001", "BTCUSDT": "0.000001", "USDTIRT": "0.01",
                             "ADAIRT": "0.1", "ADAUSDT": "0.1"},
        "pricePrecisions": {"BTCIRT": "10", "BTCUSDT": "0.01", "USDTIRT": "10",
                            "ADAIRT": "10", "ADAUSDT": "0.0001"},
        "minOrders": {"rls": "500000", "usdt": "0.5", "2": "500000", "13": "0.5"},
        "tradingFees": {
            "levelVolumes": ["0", "1000000000", "3000000000"],
            "takerFees": ["0.25", "0.2", "0.19"],
            "makerFees": ["0.25", "0.17", "0.15"],
            "takerFeesTether": ["0.13", "0.12", "0.11"],
            "makerFeesTether": ["0.1", "0.095", "0.09"],
        },
    }
    doc.update(overrides)
    return {"status": "ok", "currencies": [], "nobitex": doc}


def _parse(doc=None):
    return parse_rules_snapshot(doc if doc is not None else _payload(), endpoint=ENDPOINT, fetched_at_ms=FETCHED)


def test_precision_is_kept_raw_and_not_promoted_to_trading_rules():
    snap = _parse()
    btc = snap.markets["BTCIRT"]
    assert btc.amount_precision_raw == "0.000001"
    assert btc.price_precision_raw == "10"
    assert btc.price_tick is None
    assert btc.quantity_step is None
    assert btc.min_quantity is None
    assert btc.price_tick_status == UNKNOWN
    assert btc.quantity_step_status == UNKNOWN
    assert btc.min_quantity_status == UNKNOWN


def test_no_market_gets_a_constraint_from_precision_even_when_values_look_like_steps():
    snap = _parse()
    for market in snap.markets.values():
        assert market.price_tick is None
        assert market.quantity_step is None
        assert market.min_quantity is None


def test_markets_are_union_of_both_precision_maps():
    doc = _payload(amountPrecisions={"BTCIRT": "0.000001"}, pricePrecisions={"ETHIRT": "10"})
    snap = _parse(doc)
    assert set(snap.markets) == {"BTCIRT", "ETHIRT"}
    assert snap.markets["ETHIRT"].amount_precision_raw is None
    assert snap.markets["BTCIRT"].price_precision_raw is None


def test_min_orders_kept_raw_without_mapping_keys_to_markets():
    snap = _parse()
    assert snap.raw_min_orders == {"rls": "500000", "usdt": "0.5", "2": "500000", "13": "0.5"}


def test_fee_schedule_parsed_as_decimals():
    snap = _parse()
    assert snap.fees.taker_fees[0] == Decimal("0.25")
    assert len(snap.fees.level_volumes) == 3


def test_missing_precision_map_fails_closed():
    doc = _payload()
    del doc["nobitex"]["amountPrecisions"]
    with pytest.raises(SnapshotError, match="amountPrecisions"):
        _parse(doc)


def test_empty_precision_map_fails_closed():
    with pytest.raises(SnapshotError, match="pricePrecisions"):
        _parse(_payload(pricePrecisions={}))


def test_non_decimal_precision_fails_closed():
    with pytest.raises(SnapshotError, match="not a decimal"):
        _parse(_payload(amountPrecisions={"BTCIRT": "abc"}))


def test_non_finite_precision_fails_closed():
    with pytest.raises(SnapshotError, match="not finite"):
        _parse(_payload(amountPrecisions={"BTCIRT": "NaN"}))


def test_fee_tier_length_mismatch_fails_closed():
    doc = _payload()
    doc["nobitex"]["tradingFees"]["takerFees"] = ["0.25", "0.2"]
    with pytest.raises(SnapshotError, match="differ in length"):
        _parse(doc)


def test_negative_fee_fails_closed():
    doc = _payload()
    doc["nobitex"]["tradingFees"]["takerFees"] = ["-0.1", "0.2", "0.19"]
    with pytest.raises(SnapshotError, match="negative"):
        _parse(doc)


def test_non_object_payload_and_bad_metadata_fail_closed():
    with pytest.raises(SnapshotError):
        parse_rules_snapshot([], endpoint=ENDPOINT, fetched_at_ms=FETCHED)
    with pytest.raises(SnapshotError):
        parse_rules_snapshot(_payload(), endpoint="  ", fetched_at_ms=FETCHED)
    with pytest.raises(SnapshotError):
        parse_rules_snapshot(_payload(), endpoint=ENDPOINT, fetched_at_ms=0)


def test_content_hash_is_deterministic_and_changes_with_content():
    a = _parse()
    b = _parse()
    assert a.content_sha256 == b.content_sha256
    c = _parse(_payload(amountPrecisions={"BTCIRT": "0.00001", "BTCUSDT": "0.000001",
                                          "USDTIRT": "0.01", "ADAIRT": "0.1", "ADAUSDT": "0.1"}))
    assert c.content_sha256 != a.content_sha256


def test_save_and_reload_round_trip(tmp_path: Path):
    snap = _parse()
    out = tmp_path / "rules" / "snapshot.json"
    save_snapshot(snap, out)
    assert not (tmp_path / "rules" / "snapshot.json.tmp").exists()
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["content_sha256"] == snap.content_sha256
    assert loaded["markets"]["BTCIRT"]["quantity_step"] is None
    assert loaded["markets"]["BTCIRT"]["amount_precision_raw"] == "0.000001"


def test_diff_reports_added_removed_and_precision_changes():
    old = _parse()
    new = _parse(_payload(
        amountPrecisions={"BTCIRT": "0.00001", "BTCUSDT": "0.000001", "USDTIRT": "0.01",
                          "ADAIRT": "0.1", "ADAUSDT": "0.1", "ETHIRT": "0.00001"},
        pricePrecisions={"BTCIRT": "10", "BTCUSDT": "0.01", "USDTIRT": "10",
                         "ADAIRT": "10", "ADAUSDT": "0.0001"},
    ))
    d = diff_snapshots(old, new)
    assert d["content_changed"] is True
    assert d["markets_added"] == ["ETHIRT"]
    assert d["markets_removed"] == []
    assert d["precision_changed"] == ["BTCIRT"]
    assert d["fees_changed"] is False


def test_identical_snapshots_produce_empty_diff():
    d = diff_snapshots(_parse(), _parse())
    assert d == {
        "content_changed": False,
        "markets_added": [],
        "markets_removed": [],
        "precision_changed": [],
        "fees_changed": False,
        "min_orders_changed": False,
    }


def test_raw_status_constant_is_available_for_callers():
    assert RAW_UNCONFIRMED == "API_RAW_UNCONFIRMED"


def test_flat_payload_without_nobitex_envelope_is_rejected():
    flat = _payload()["nobitex"]
    with pytest.raises(SnapshotError, match="status is not ok"):
        _parse(flat)


def test_status_not_ok_is_rejected():
    doc = _payload()
    doc["status"] = "failed"
    with pytest.raises(SnapshotError, match="status is not ok"):
        _parse(doc)


def test_missing_nobitex_object_is_rejected():
    with pytest.raises(SnapshotError, match="missing nobitex"):
        _parse({"status": "ok"})


def test_fee_cross_check_agrees_with_configured_base_tier():
    assert fee_mismatches(_parse(), taker_irt=Decimal("0.0025"), taker_usdt=Decimal("0.0013")) == []


def test_fee_cross_check_reports_disagreement_without_changing_values():
    snap = _parse()
    problems = fee_mismatches(snap, taker_irt=Decimal("0.0020"), taker_usdt=Decimal("0.0013"))
    assert len(problems) == 1 and "IRT" in problems[0]
    assert snap.fees.taker_fees[0] == Decimal("0.25")
