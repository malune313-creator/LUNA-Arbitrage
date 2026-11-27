"""Strict, read-only Nobitex fee-profile parsing and fee provenance.

The profile's fee/feeUsdt fields are preserved as raw values. Their numeric unit
and the asset from which a fee is deducted are NOT inferred. A caller must
supply an explicit rate unit and per-market fee-asset evidence before pricing.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Mapping


class FeeRateUnit(str, Enum):
    FRACTION = "FRACTION"
    PERCENT = "PERCENT"


@dataclass(frozen=True, slots=True)
class FeeProfileSnapshot:
    fee_raw: str
    fee_usdt_raw: str
    fetched_at_ms: int
    source: str
    profile_id: str | None = None

    def __post_init__(self) -> None:
        if self.fetched_at_ms <= 0:
            raise ValueError("fetched_at_ms must be positive")
        if not self.source.strip():
            raise ValueError("fee profile source is required")
        for name in ("fee_raw", "fee_usdt_raw"):
            try:
                value = Decimal(getattr(self, name))
            except (InvalidOperation, ValueError) as exc:
                raise ValueError(f"{name} must be a decimal string") from exc
            if not value.is_finite() or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")

    @classmethod
    def from_payload(cls, payload: Mapping, *, fetched_at_ms: int, source: str) -> "FeeProfileSnapshot":
        if payload.get("status") != "ok":
            raise ValueError("profile payload status is not ok")
        profile = payload.get("profile")
        if not isinstance(profile, Mapping):
            raise ValueError("profile payload is missing the profile object")
        if "fee" not in profile or "feeUsdt" not in profile:
            raise ValueError("profile payload is missing fee or feeUsdt")
        return cls(str(profile["fee"]), str(profile["feeUsdt"]), fetched_at_ms,
                   source, str(profile.get("id")) if profile.get("id") is not None else None)

    def rate_for_quote(self, quote_asset: str, unit: FeeRateUnit) -> Decimal:
        key = {"IRT": "fee_raw", "USDT": "fee_usdt_raw"}.get(quote_asset)
        if key is None:
            raise ValueError(f"no Nobitex profile fee field for quote asset: {quote_asset}")
        raw = Decimal(getattr(self, key))
        rate = raw / Decimal("100") if unit is FeeRateUnit.PERCENT else raw
        if not (Decimal("0") <= rate < Decimal("1")):
            raise ValueError("normalized fee rate must be in [0, 1)")
        return rate
