from decimal import Decimal
import pytest
from luna.accounting import PnlStatus,classify_realized_pnl
D=Decimal

def test_realized_pnl_only_when_cycle_closes_without_residual_inventory():
 r=classify_realized_pnl({"IRT":D("125000"),"BTC":D("0"),"ETH":D("0")},"IRT")
 assert r.status is PnlStatus.REALIZED
 assert r.realized_pnl==D("125000")

def test_residual_inventory_holds_pnl_recognition():
 r=classify_realized_pnl({"IRT":D("-100000"),"BTC":D("0.001")},"IRT")
 assert r.status is PnlStatus.HOLD
 assert r.realized_pnl is None
 assert r.residual_assets==("BTC",)

def test_missing_accounting_asset_holds():
 r=classify_realized_pnl({"BTC":D("0")},"IRT")
 assert r.status is PnlStatus.HOLD
 assert r.reason=="ACCOUNTING_ASSET_DELTA_MISSING"

def test_invalid_delta_rejected():
 with pytest.raises(ValueError):
  classify_realized_pnl({"IRT":D("NaN")},"IRT")
