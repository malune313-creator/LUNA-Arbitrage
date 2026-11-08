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
quote_option_codes map. It does not split concatenated market symbols by guess.
It maps pricePrecisions to price_tick, amountPrecisions to quantity_step, and
minOrders to min_notional. Active status requires both mapped assets to appear
in activeCurrencies.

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
