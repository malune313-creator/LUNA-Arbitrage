from decimal import Decimal
import pytest
from luna.nobitex_options import NobitexOptionsError,parse_nobitex_options

def payload():
 return {"status":"ok","nobitex":{"activeCurrencies":["btc","rls","usdt"],
  "amountPrecisions":{"BTCIRT":"0.000001","BTCUSDT":"0.000001"},
  "pricePrecisions":{"BTCIRT":"10","BTCUSDT":"0.01"},
  "minOrders":{"rls":"3000000","usdt":"11"}}}

def test_options_metadata_is_normalized_without_guessing_fees_or_min_quantity():
 registry=parse_nobitex_options(payload(),
  {"BTCIRT":("BTC","IRT"),"BTCUSDT":("BTC","USDT")},
  {"BTC":"btc","IRT":"rls","USDT":"usdt"})
 irr=registry.get("BTCIRT")
 assert irr.price_precision==Decimal("10")
 assert irr.amount_precision==Decimal("0.000001")
 assert irr.price_tick is None and irr.quantity_step is None  # precision is never a tick or step
 assert irr.min_notional==Decimal("3000000")
 assert irr.fee_rate is None and irr.min_quantity is None
 assert registry.eligible()==()

def test_missing_quote_mapping_leaves_minimum_notional_unknown():
 registry=parse_nobitex_options(payload(),{"BTCIRT":("BTC","IRT")},{"BTC":"btc"})
 assert registry.get("BTCIRT").min_notional is None

def test_inactive_asset_does_not_create_active_market():
 data=payload(); data["nobitex"]["activeCurrencies"]=["btc"]
 registry=parse_nobitex_options(data,{"BTCIRT":("BTC","IRT")},{"BTC":"btc","IRT":"rls"})
 assert not registry.get("BTCIRT").is_active

def test_invalid_options_schema_rejected():
 with pytest.raises(NobitexOptionsError):
  parse_nobitex_options({"status":"failed"},{},{})
