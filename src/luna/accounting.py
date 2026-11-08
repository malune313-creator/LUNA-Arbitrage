"""Deterministic realized-P&L classification for closed paper cycles."""
from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Mapping

class PnlStatus(str,Enum):
    REALIZED="REALIZED"
    HOLD="HOLD"

@dataclass(frozen=True,slots=True)
class PnlResult:
    status:PnlStatus
    accounting_asset:str
    realized_pnl:Decimal|None
    residual_assets:tuple[str,...]
    reason:str

def classify_realized_pnl(deltas:Mapping[str,Decimal],accounting_asset:str)->PnlResult:
    """Recognize P&L only when all non-numeraire inventory deltas net to zero."""
    if not accounting_asset:
        raise ValueError("accounting_asset is required")
    if not deltas:
        raise ValueError("settlement deltas are required")
    for asset,amount in deltas.items():
        if not asset or not amount.is_finite():
            raise ValueError("asset names and finite Decimal deltas are required")
    if accounting_asset not in deltas:
        return PnlResult(PnlStatus.HOLD,accounting_asset,None,tuple(sorted(deltas)),
                         "ACCOUNTING_ASSET_DELTA_MISSING")
    residual=tuple(sorted(asset for asset,amount in deltas.items()
                          if asset!=accounting_asset and amount!=0))
    if residual:
        return PnlResult(PnlStatus.HOLD,accounting_asset,None,residual,
                         "RESIDUAL_NON_ACCOUNTING_INVENTORY")
    return PnlResult(PnlStatus.REALIZED,accounting_asset,deltas[accounting_asset],(),
                     "CLOSED_CYCLE_NET_ACCOUNTING_DELTA")
