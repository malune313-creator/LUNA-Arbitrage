# Market-driven discovery with IRT/USDT anchor assets

- Decision ID: LUNA-DISC-ANCHOR-001
- Status: Implemented in the discovery core; live-service integration is conditional on verified per-market fee metadata.
- Scope: Nobitex Phase 1, paper-only discovery. No live order capability is added.

## NEXUS basis

This decision follows the NEXUS v5.0 Master Architecture & Engineering Specification, revision 1.4 (derived from the NEXUS v4.2.0 package), together with its Nobitex domain appendix. The NEXUS appendix states that market pairs must be discovered dynamically, that every pair contributes conversion directions to a graph, and that executable pricing must use the correct order-book side rather than last price or mid-price. It also requires market status, order-book availability, fee metadata, precision and minimum constraints to be verified before a route is treated as executable.

The official Nobitex API documentation describes `GET /v3/orderbook/all` for public order books across symbols and `GET /market/stats` for market statistics:
- https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md

## Decision

IRT and USDT are the only configured **route origins / accounting anchors**. They are not a whitelist for market graph membership.

1. Every admitted `MarketSpec` contributes two directed graph edges: quote → base and base → quote.
2. Discovery starts only from configured anchors (by default IRT and USDT).
3. A candidate must be a closed simple cycle returning to the same anchor from which it started.
4. Any number of non-anchor assets may appear within the bounded route, subject to the configured leg limit.
5. A route does not need to contain both anchors. It must be accounted for in exactly one anchor asset.
6. Intermediate/intermediate pairs (for example BTC/ETH) are eligible graph edges when their metadata and pricing inputs are validated.
7. Multiplier-denominated symbols (1K_/1M_) remain excluded until their price, quantity and fee scales are verified.
8. The current four-leg maximum is an explicit bounded-search budget for the MVP, not a consequence of having two anchors.

Examples of structurally eligible routes (not claims that these exact markets are currently listed or profitable):

- IRT → BTC → ETH → USDT → IRT
- USDT → BTC → IRT → ETH → USDT
- IRT → DOGE → USDT → IRT

## Fail-closed pricing requirements

Graph admission is not execution eligibility. Every leg still requires:
- a live/valid market identity and a matching order book;
- verified tick, quantity step, minimum quantity and minimum notional;
- verified fee rate and fee-asset semantics;
- fresh, synchronized, non-crossed depth sufficient for the requested amount;
- deterministic Decimal pricing, correct bid/ask direction and net-profit calculation.

A market may therefore participate in topology discovery but still be rejected at pricing or risk admission. Cross-rate warm-up/quarantine is required only for assets with both direct IRT- and USDT-quoted markets. An asset with only one anchor market (for example BNBIRT without BNBUSDT) cannot produce an independent direct cross-rate comparison; it remains subject to liveness, book-integrity, freshness, constraints and pricing gates.

## Current implementation boundary

The discovery core now admits intermediate/intermediate markets and restricts cycle origins to IRT/USDT. Tests include a four-leg path using BTC/ETH as intermediate conversion assets.

The current live MVP market builder (`src/luna/mvp/feed.py::markets_for`) still creates `MarketSpec` only for pairs whose quote asset is IRT or USDT. This is intentional fail-closed behavior: the live configuration currently supplies only the IRT-quoted and USDT-quoted fee rates, and does not yet supply verified per-market fee metadata (including fee-asset semantics) for arbitrary intermediate/intermediate pairs. It also does not yet join an authoritative active/closed market-status catalog into `MarketSpec`; the presence of a symbol in an order-book response alone is not accepted as proof that a market is active.

Consequently, the topology change is implemented and testable in the core, but live service discovery of BTC/ETH-style intermediate pairs remains **BLOCKED / NOT VERIFIED** until authoritative market status, per-market fee metadata/fee-asset semantics, and the corresponding feed-to-canonical-market mapping are implemented and tested. Do not substitute zero fees or infer a fee from the quote asset.

## Acceptance criteria

- [x] All admitted market specs produce both directed edges.
- [x] Intermediate/intermediate pairs are not rejected merely because they do not touch IRT/USDT.
- [x] Cycle enumeration is restricted to configured IRT/USDT origins in discovery.
- [x] A four-leg synthetic route can traverse BTC/ETH intermediate assets and close in IRT.
- [ ] Live market builder can admit an intermediate pair only with verified fee metadata and supported fee semantics.
- [ ] Representative live Nobitex market catalog, order books, constraints and fees pass end-to-end paper validation.
- [ ] No synthetic market rules are introduced into the primary paper service.

## Change control

No fee schedule, market rule, capital amount, slippage limit, risk threshold, live API permission, or Render setting is changed by this decision. The change affects deterministic paper opportunity discovery only.
