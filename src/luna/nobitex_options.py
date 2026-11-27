"""Strict parser for documented Nobitex public system options.

The endpoint supplies precision/minimum-order metadata but does not provide
verified per-market spot trading fees or minimum base quantities in this
contract. Those fields remain unknown and therefore block market eligibility.
"""
from __future__ import annotations
from decimal import Decimal, InvalidOperation
from typing import Mapping
from luna.market_registry import MarketMetadata, MarketRegistry
from luna.min_notional_floor import strict_min_notional

class NobitexOptionsError(ValueError):
    pass

def _decimal_field(mapping: Mapping, key: str, label: str) -> Decimal | None:
    raw=mapping.get(key)
    if raw is None:
        return None
    try:
        value=Decimal(str(raw))
    except (InvalidOperation, ValueError):
        raise NobitexOptionsError(f"invalid {label} for {key}") from None
    if not value.is_finite() or value <= 0:
        raise NobitexOptionsError(f"{label} must be finite and positive for {key}")
    return value

def options_object(payload: Mapping) -> Mapping:
    """The public envelope {"status": "ok", ..., "nobitex": {...}}. Shared by every reader of /v2/options."""
    if payload.get("status") != "ok":
        raise NobitexOptionsError("Nobitex options response status is not ok")
    nobitex=payload.get("nobitex")
    if not isinstance(nobitex, Mapping):
        raise NobitexOptionsError("missing nobitex options object")
    return nobitex

def parse_nobitex_options(
    payload: Mapping,
    market_assets: Mapping[str, tuple[str,str]],
    asset_option_codes: Mapping[str,str],
) -> MarketRegistry:
    """Normalize supplied market pairs using explicit asset and quote-code maps.

    market_assets must come from a separately verified public market catalogue;
    this parser never guesses where concatenated symbols split into assets.
    quote_option_codes explicitly maps normalized quote assets (e.g. IRT) to
    the key used by Nobitex minOrders (e.g. rls).
    """
    nobitex=options_object(payload)
    active=nobitex.get("activeCurrencies")
    amount=nobitex.get("amountPrecisions")
    price=nobitex.get("pricePrecisions")
    minimums=nobitex.get("minOrders")
    if not isinstance(active,list) or not isinstance(amount,Mapping) or not isinstance(price,Mapping) or not isinstance(minimums,Mapping):
        raise NobitexOptionsError("required options fields have invalid or missing schemas")
    active_set={str(item).upper() for item in active}
    markets=[]
    for symbol,(base,quote) in sorted(market_assets.items()):
        quote_code=asset_option_codes.get(quote)
        min_notional=strict_min_notional(quote, _decimal_field(minimums,quote_code,"min order value")) if quote_code else None
        markets.append(MarketMetadata(
            symbol=symbol,
            base_asset=base,
            quote_asset=quote,
            is_spot=True,
            is_active=(
                asset_option_codes.get(base, base.lower()).upper() in active_set
                and asset_option_codes.get(quote, quote.lower()).upper() in active_set
            ),
            fee_rate=None,
            # Precisions are decimal-place counts, not tick or step sizes; they are never promoted.
            price_tick=None,
            quantity_step=None,
            price_precision=_decimal_field(price,symbol,"price precision"),
            amount_precision=_decimal_field(amount,symbol,"amount precision"),
            min_quantity=None,
            min_notional=min_notional,
            source="Nobitex GET /v2/options; market pair mapping supplied explicitly",
        ))
    return MarketRegistry(markets)
