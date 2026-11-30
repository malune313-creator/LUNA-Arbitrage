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

See `docs/nexus/STATUS.md` (status), `docs/nexus/` (governance records), and the increment specifications in `docs/` for scope, assumptions, and limitations.


## 14-stage delivery governance

The mandatory lifecycle and release gates are documented in [PROJECT_MASTER_PLAN.md](docs/PROJECT_MASTER_PLAN.md). Current baseline and open items are in `docs/nexus/STATUS.md`. Remaining planned increments include long-duration stability evidence, observability, and release hardening. An increment is complete only when its implementation and acceptance tests exist.

The paper pipeline uses public Nobitex data. Long-duration stability, current market rules and profitability remain under validation.

## Nobitex data reference

See [NOBITEX_SPOT_ARBITRAGE_DATA_REFERENCE.md](docs/NOBITEX_SPOT_ARBITRAGE_DATA_REFERENCE.md) for the official API research register, endpoint inventory, market-data semantics, rate limits, precision/minimum-order caveats, fee evidence requirements, and outstanding validation items.
- [Nobitex public-data capture runbook](docs/NOBITEX_PUBLIC_DATA_CAPTURE_RUNBOOK.md)
### Nobitex read-only capture utility

A standard-library collector for unauthenticated public REST snapshots is available at [`tools/nobitex_public_capture.py`](tools/nobitex_public_capture.py). It captures `/v2/options`, `/v3/orderbook/all`, `/market/stats`, and per-symbol order books/trades, retaining raw JSON, timestamps, request latency, API-level status, SHA-256 hashes, and a manifest. It never calls private or order-writing endpoints.

Example (run only from an allowed network environment):

```bash
python tools/nobitex_public_capture.py --output-dir nobitex_capture_first --symbols BTCIRT BTCUSDT
```

The collector has mocked unit tests in `tests/test_nobitex_public_capture.py`. These tests do not prove live endpoint compatibility. The script does not collect WebSocket frames; use the separate capture runbook for that stage.


