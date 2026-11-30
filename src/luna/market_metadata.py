"""Load operator-reviewed canonical Nobitex market metadata (never infer fee semantics)."""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from luna.market_registry import MarketMetadata, MarketRegistry


def _decimal(value):
    if value is None:
        return None
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return result if result.is_finite() else None


def load_market_registry(path: Path | None) -> MarketRegistry:
    """Load canonical market metadata. Missing file or any unknown mandatory field means no eligibility."""
    if path is None:
        return MarketRegistry(())
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    if document.get("schema_version") != "1.0":
        raise ValueError("market metadata schema_version must be 1.0")
    rows = document.get("markets")
    if not isinstance(rows, list):
        raise ValueError("market metadata must contain a markets list")
    items = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            items.append(MarketMetadata(
                symbol=str(row["symbol"]),
                base_asset=str(row["base_asset"]),
                quote_asset=str(row["quote_asset"]),
                is_spot=row.get("market_type") == "SPOT",
                is_active=row.get("status") == "ACTIVE",
                fee_rate=_decimal(row.get("fee_rate")),
                price_tick=_decimal(row.get("price_tick")),
                quantity_step=_decimal(row.get("quantity_step")),
                min_quantity=_decimal(row.get("min_quantity")),
                min_notional=_decimal(row.get("min_notional")),
                source=str(row.get("source") or ""),
                price_precision=_decimal(row.get("price_precision")),
                amount_precision=_decimal(row.get("amount_precision")),
                exchange=str(row.get("exchange") or "nobitex"),
                fee_asset=row.get("fee_asset"),
                fee_source=row.get("fee_source"),
                fee_observed_ms=int(row["fee_observed_ms"]) if row.get("fee_observed_ms") is not None else None,
                fee_profile_id=str(row["fee_profile_id"]) if row.get("fee_profile_id") is not None else None,
                quote_unit=str(row.get("quote_unit") or ("RLS" if row.get("quote_asset") == "IRT" else row.get("quote_asset"))),
            ))
        except (KeyError, TypeError, ValueError):
            continue
    return MarketRegistry(items)
