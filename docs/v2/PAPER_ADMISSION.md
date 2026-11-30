# Paper Execution Admission Controls

The paper-execution admission wrapper applies the following ordered controls: required market metadata and quantity/minimum checks; freshness and cross-book timestamp skew; spread and visible-depth liquidity; depth-aware multi-leg pricing and proportional output-asset fees; then per-leg VWAP slippage checks against the configured basis-point ceiling.

Slippage is measured against the midpoint and uses the gross exchange base quantity, before output-asset fees. No live order is submitted. This remains a pre-trade estimate over a static visible snapshot; it does not model latency drift, partial fills, queue priority, or fees beyond the currently supported proportional output-asset mode.
