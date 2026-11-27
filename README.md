# LUNA — Nobitex Intra-Exchange Arbitrage

Deterministic, event-driven **single-exchange Nobitex Spot** triangular and multi-asset arbitrage research system.

## Safety boundary
- Current operating mode: public market data, historical replay, and paper simulation only.
- No live order placement, cancellation, withdrawal, or private-account trading is implemented.
- All monetary calculations use `Decimal`; market decisions are deterministic and rule-based.
- Never treat last-traded price as an executable price.
- Cross-exchange arbitrage is outside the project scope.

## Engineering baseline
The reviewed local package contains:
- Nobitex public REST and WebSocket market-data adapters.
- Order-book normalization, market identity/catalog, fees, precision and constraints.
- Directed market graph, cycle discovery, executable conversion, paper-cycle execution.
- Profitability screening, opportunity scanning, portfolio risk admission.
- Historical order-book replay and JSONL market-data archive.
- Offline automated tests.

**Validation:** see `docs/nexus/STATUS.md` (single source of truth for status, counts and open items). Run with `PYTHONPATH=src:tests python -m pytest -q`. These tests use fixtures and mocked transports; they do not establish strategy profitability.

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

See `docs/nexus/STATUS.md` (status), `docs/nexus/` (governance records), and the increment specifications in `docs/` for scope, assumptions, and limitations. The market-discovery anchor policy is recorded in [`docs/market-discovery-anchor-graph.md`](docs/market-discovery-anchor-graph.md).


## 14-stage delivery governance

The mandatory lifecycle and release gates are documented in [PROJECT_MASTER_PLAN.md](docs/PROJECT_MASTER_PLAN.md). Current baseline and open items are in `docs/nexus/STATUS.md`. Remaining planned increments include long-duration stability evidence, observability, and release hardening. An increment is complete only when its implementation and acceptance tests exist.

Public REST and WebSocket reads have run from the Render deployment. Long-duration stability and empirical profitability are not yet validated. Market tick, step and minimum quantity are not verified for any market, so no market is executable (fail closed).
