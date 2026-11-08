"""Deterministic paper risk admission over explicit multi-asset reservations."""
from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Mapping


class RiskDecision(str, Enum):
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    HOLD = "HOLD"


@dataclass(frozen=True, slots=True)
class RiskPolicy:
    max_cycle_capital: Decimal
    max_total_capital: Decimal
    max_open_cycles: int
    accounting_asset: str
    max_asset_exposure: Mapping[str, Decimal]

    def __post_init__(self) -> None:
        for name in ("max_cycle_capital", "max_total_capital"):
            value = getattr(self, name)
            if not value.is_finite() or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        if self.max_open_cycles <= 0:
            raise ValueError("max_open_cycles must be positive")
        if not self.accounting_asset:
            raise ValueError("accounting_asset is required")
        if not self.max_asset_exposure:
            raise ValueError("explicit per-asset exposure limits are required")
        for asset, limit in self.max_asset_exposure.items():
            if not asset or not limit.is_finite() or limit <= 0:
                raise ValueError("asset exposure limits must be finite and positive")


@dataclass(frozen=True, slots=True)
class RiskResult:
    decision: RiskDecision
    reason_codes: tuple[str, ...]
    explanations: tuple[str, ...]


def evaluate_reservation_risk(
    requested: Mapping[str, Decimal],
    current_reserved: Mapping[str, Decimal],
    active_cycles: int,
    policy: RiskPolicy | None,
) -> RiskResult:
    """Validate candidate capital against explicit cycle, aggregate and asset caps.

    Amounts must be expressed in the same canonical unit per asset. This gate
    does not convert unlike assets into a common numeraire.
    """
    if policy is None:
        return RiskResult(RiskDecision.HOLD, ("RISK_POLICY_MISSING",),
                          ("Risk policy is not configured.",))
    if active_cycles < 0:
        raise ValueError("active_cycles cannot be negative")
    if not requested:
        return RiskResult(RiskDecision.REJECT, ("EMPTY_RESERVATION",),
                          ("No capital reservation was supplied.",))
    for mapping in (requested, current_reserved):
        for asset, amount in mapping.items():
            if not asset or not amount.is_finite() or amount < 0:
                raise ValueError("exposures must have asset names and finite non-negative amounts")
    reasons: list[str] = []
    explanations: list[str] = []
    if policy.accounting_asset not in requested:
        return RiskResult(RiskDecision.HOLD, ("ACCOUNTING_ASSET_RESERVATION_MISSING",),
                          (f"Reservation must include accounting asset {policy.accounting_asset}.",))
    # Capital caps are denominated only in the configured accounting asset.
    cycle_total = requested[policy.accounting_asset]
    total_reserved = current_reserved.get(policy.accounting_asset, Decimal("0"))
    if cycle_total > policy.max_cycle_capital:
        reasons.append("MAX_CYCLE_CAPITAL_EXCEEDED")
        explanations.append("Requested cycle capital exceeds the configured cycle cap.")
    if total_reserved + cycle_total > policy.max_total_capital:
        reasons.append("MAX_TOTAL_CAPITAL_EXCEEDED")
        explanations.append("Aggregate reserved capital would exceed the configured total cap.")
    if active_cycles >= policy.max_open_cycles:
        reasons.append("MAX_OPEN_CYCLES_REACHED")
        explanations.append("The configured maximum number of active cycles is already reached.")
    for asset, amount in sorted(requested.items()):
        limit = policy.max_asset_exposure.get(asset)
        if limit is None:
            reasons.append(f"ASSET_LIMIT_MISSING:{asset}")
            explanations.append(f"No exposure limit is configured for {asset}.")
            continue
        if current_reserved.get(asset, Decimal("0")) + amount > limit:
            reasons.append(f"MAX_ASSET_EXPOSURE_EXCEEDED:{asset}")
            explanations.append(f"Requested exposure would exceed the configured limit for {asset}.")
    if reasons:
        # Missing policy detail is HOLD; breached explicit limits are REJECT.
        missing = any(code.startswith("ASSET_LIMIT_MISSING:") for code in reasons)
        return RiskResult(RiskDecision.HOLD if missing else RiskDecision.REJECT,
                          tuple(reasons), tuple(explanations))
    return RiskResult(RiskDecision.ACCEPT, (), ("All configured paper risk limits passed.",))
