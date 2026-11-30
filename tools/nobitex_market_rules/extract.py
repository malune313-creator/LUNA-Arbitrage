"""Build a market-rules artifact from a saved public /v2/options response.

Read-only, offline. Input is the JSON you saved with:
  curl -s https://apiv2.nobitex.ir/v2/options -o nobitex_options.json

Symbols are taken from the keys of amountPrecisions and pricePrecisions. Only the IRT and USDT
hubs are split (suffix match). tick_size and step_size are always null: the exchange publishes
decimal-place precisions, not tick or step sizes, so those rules stay UNKNOWN.

Usage:
  python extract.py nobitex_options.json --out market_rules.json
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from luna.min_notional_floor import MIN_ORDER_KEY_BY_QUOTE, quote_of
from luna.nobitex_options import parse_nobitex_options

HUBS = MIN_ORDER_KEY_BY_QUOTE  # hub -> minOrders key in /v2/options (single source)
SCHEMA_VERSION = "1.0"


def _split(symbol: str) -> tuple[str, str] | None:
    quote = quote_of(symbol)
    if quote is None or len(symbol) <= len(quote):
        return None
    return symbol[: -len(quote)], quote


def build_rules(payload: dict, observed_at: str | None = None) -> dict:
    nobitex = payload.get("nobitex") if isinstance(payload, dict) else None
    if not isinstance(nobitex, dict):
        raise ValueError("missing nobitex options object")
    symbols = set(nobitex.get("amountPrecisions", {})) | set(nobitex.get("pricePrecisions", {}))
    market_assets: dict[str, tuple[str, str]] = {}
    skipped: list[str] = []
    for symbol in sorted(symbols):
        split = _split(symbol)
        if split is None:
            skipped.append(symbol)  # other quote assets are out of LUNA's hub policy
            continue
        market_assets[symbol] = split
    asset_codes = {"IRT": HUBS["IRT"], "USDT": HUBS["USDT"]}
    for base, _ in market_assets.values():
        asset_codes[base] = base.lower()
    registry = parse_nobitex_options(payload, market_assets, asset_codes)
    stamp = observed_at or datetime.now(timezone.utc).isoformat()
    markets = []
    for item in (registry.get(s) for s in sorted(market_assets)):
        markets.append({
            "exchange": "NOBITEX", "symbol": item.symbol,
            "base_asset": item.base_asset, "quote_asset": item.quote_asset,
            "is_active": item.is_active,
            "price_precision": str(item.price_precision) if item.price_precision is not None else None,
            "amount_precision": str(item.amount_precision) if item.amount_precision is not None else None,
            "tick_size": None, "step_size": None, "min_quantity": None,
            "min_notional": str(item.min_notional) if item.min_notional is not None else None,
            "min_notional_unit": ("rial" if item.quote_asset == "IRT" else "usdt") if item.min_notional is not None else None,
            "fee_rate": None,
            "verification": {
                "precision": "OFFICIAL_DOCUMENTED (decimal places only)",
                "tick_size": "UNKNOWN", "step_size": "UNKNOWN", "min_quantity": "UNKNOWN",
                "min_notional": "OFFICIAL_DOCUMENTED" if item.min_notional is not None else "UNKNOWN",
            },
            "source": "GET /v2/options", "observed_at": stamp,
        })
    return {"schema_version": SCHEMA_VERSION, "markets": markets, "skipped_non_hub_symbols": skipped,
            "eligible_markets": [],  # none until tick/step are verified
            "note": "Eligibility is blocked: tick_size, step_size and min_quantity are UNKNOWN for every market."}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("options_json", type=Path)
    parser.add_argument("--out", type=Path, default=Path("market_rules.json"))
    args = parser.parse_args(argv)
    payload = json.loads(args.options_json.read_text(encoding="utf-8"))
    doc = build_rules(payload)
    args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"markets={len(doc['markets'])} skipped={len(doc['skipped_non_hub_symbols'])} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
