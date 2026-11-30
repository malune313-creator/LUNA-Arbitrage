# Cycle Admission Orchestrator

evaluate_cycle applies the required admission order: required-book presence, freshness and cross-book skew, visible spread/depth liquidity screen, then sequential executable-depth cycle pricing and proportional output-asset fees.

All thresholds are explicit policy objects; now_ms is injected. The quote is not an execution guarantee. Displayed depth can vanish, fee semantics remain limited to proportional output-asset fees, and slippage/latency/partial fills are not yet modeled.
