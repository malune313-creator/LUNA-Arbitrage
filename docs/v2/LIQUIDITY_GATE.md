# Liquidity Admission Gate

The liquidity gate measures top-of-book relative spread in basis points and sums visible base-asset quantity across every supplied bid and ask level. It rejects markets exceeding the configured spread or falling below the configured visible base-depth floor.

Both policy thresholds are explicit Decimal configuration. There are no assumed Nobitex defaults. The metric is a screening gate, not a proof that a multi-leg order can execute: route-specific amount capacity remains enforced by sequential depth consumption in cycle pricing.

Limitations: displayed depth can disappear; this version does not estimate queue position, hidden liquidity, market impact beyond visible levels, or execution latency. It must be combined with freshness validation and route-specific full-depth pricing.
