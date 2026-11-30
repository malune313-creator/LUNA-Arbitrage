# Freshness-Gated Cycle Pricing

price_cycle_with_freshness is the orchestration-safe entry point for pricing a candidate cycle. It selects exactly the books referenced by the cycle, rejects missing books, runs the explicit freshness policy against an injected timestamp, and only then calls the existing depth-aware pricing engine.

The lower-level price_cycle remains available for isolated mathematical tests and internal use; production scan orchestration must call the freshness-gated wrapper. Policy thresholds are supplied by configuration and must be calibrated from observed feed behavior.

This wrapper does not establish WebSocket sequence continuity, guarantee simultaneous snapshots, or implement liquidity buffers beyond the existing full-depth executable check.

Tests cover fresh acceptance, stale rejection, cross-book skew rejection, and missing-book rejection.
