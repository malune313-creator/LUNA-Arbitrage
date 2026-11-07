# LUNA — Nobitex Intra-Exchange Arbitrage

Deterministic, event-driven **single-exchange Nobitex Spot** triangular and multi-asset arbitrage research system.

## Safety boundary
- Current operating mode: public market data, historical replay, and paper simulation only.
- No live order placement, cancellation, withdrawal, or private-account trading is implemented.
- All monetary calculations use `Decimal`; market decisions are deterministic and rule-based.
- Never treat last-traded price as an executable price.
- Cross-exchange arbitrage is outside the project scope.

## Engineering baseline
The reviewed local Increment 1.6 package contains:
- Nobitex public REST and WebSocket market-data adapters.
- Order-book normalization, market identity/catalog, fees, precision and constraints.
- Directed market graph, cycle discovery, executable conversion, paper-cycle execution.
- Profitability screening, opportunity scanning, portfolio risk admission.
- Historical order-book replay and JSONL market-data archive.
- Offline automated tests.

**Validation snapshot:** 152 offline tests passed; compile check passed. These tests use fixtures/mocked transports and do not establish live Nobitex connectivity or strategy profitability.

## Installation

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e '.[test]'
```

## Test

```bash
pytest -q
python -m compileall -q src tests
```

See `docs/ENGINEERING_LOG.md` and the increment specifications in `docs/` for scope, assumptions, and limitations.
