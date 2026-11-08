# LUNA Data Fabric Core (scaffold)

This package is an independently buildable foundation for read-only public market-data collection. It does not replace the original LUNA arbitrage engine and does not implement live trading.

## Current scope

- Decimal-only financial value parsing.
- Immutable order-book and health models.
- Freshness, sorting, positivity, and crossed-book validation.
- GET-only HTTPS endpoint policy with exact host/path allowlists.
- Deterministic route selection isolated by venue.
- Conservative route registry: unverified WebSocket contracts remain disabled.

## Install and test

```bash
python -m venv .venv
python -m pip install -e '.[test]'
pytest
```

## Safety boundary

No exchange credentials, private-account APIs, order placement, cancellation, withdrawals, or deposit endpoints are included. A fallback is valid only for the same venue and exact market identity. Another exchange's order book must never be substituted for a failed venue.

## Not yet implemented

Concrete HTTP/WebSocket clients, exchange-specific payload parsers, sequence-aware local book builders, rate-limit enforcement, persistent archive, end-to-end LUNA scan/risk/paper pipeline, dashboard, live read-only smoke tests, and soak tests. The registry's enabled flag is not a live-availability assertion.
