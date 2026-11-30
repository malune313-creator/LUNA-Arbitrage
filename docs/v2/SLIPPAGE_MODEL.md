# Slippage and Visible-Book Market Impact

The estimator consumes the relevant side of the order book for a requested base quantity, calculates VWAP, and measures adverse deviation from the book midpoint in basis points. Buy impact is (VWAP-mid)/mid; sell impact is (mid-VWAP)/mid. Insufficient visible depth is a hard rejection.

The policy threshold is an explicit Decimal value; no exchange-specific default is assumed. This is an instantaneous visible-book estimate only: it does not predict future price movement, latency drift, queue position, hidden liquidity, fees, or partial-fill probability. It must not be interpreted as a guarantee of realized execution price.
