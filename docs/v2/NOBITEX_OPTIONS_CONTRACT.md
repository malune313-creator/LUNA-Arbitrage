# Nobitex Public Options Normalization Contract

## Verified source
The official Nobitex API documentation describes public
GET https://apiv2.nobitex.ir/v2/options with no authentication. Its documented
response includes activeCurrencies, minOrders, amountPrecisions and
pricePrecisions under the nobitex object. The precision maps are keyed by
market symbol; minOrders is keyed by quote currency code.

Official source: https://github.com/nobitex/docs-api/blob/master/source/includes/_other.md

## Normalization
parse_nobitex_options requires an explicit market_assets map and explicit
asset_option_codes map. It does not split concatenated market symbols by guess.
pricePrecisions and amountPrecisions are kept as raw values only. They are not
mapped to price_tick or quantity_step: the documented fields do not state that
a precision is a tick or a step, and no operator-confirmed source does either.
Owner decision 2026-11-27 (DECISION-3): amountPrecisions is the quantity_step and
pricePrecisions is the price_tick, recorded as OPERATOR_CONFIRMED with the owner
statement as source. min_quantity is not published and stays null (UNKNOWN), so
no market becomes executable. Built by build_owner_rules_document().
minOrders is the min_notional (owner decision 2026-11-27, DECISION-4), used as the
live value; the documented floors in min_notional_floor.py are for reference only. Active status requires both
mapped assets to appear in activeCurrencies.

Raw snapshot storage and diffing: src/luna/mvp/exchange_snapshot.py (2026-11-27).
Precision values there never produce a trading constraint.

## Deliberate ineligibility
This documented endpoint does not provide verified per-market Spot trading
fee rates or a minimum base quantity in the documented options fields.
fee_rate and min_quantity therefore remain None. MarketRegistry correctly
keeps these markets out of the eligible set until a separate authoritative
source supplies those values. Withdrawal fees are not trading fees and must
never be substituted.

## Safety
Malformed status/schema/numeric values are rejected. Unknown values are not
defaulted. The parser does not make exchange requests; it is deterministic
over a captured API payload and suitable for fixture/replay testing.
