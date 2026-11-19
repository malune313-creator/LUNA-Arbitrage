# LUNA — Audit: Credentials, Dashboard, Analytics, Persistence (Part 18)

Date: 2026-11-20
Basis: `origin/rebuild-v2` (src/luna, docs/v2), `origin/feature/data-fabric-core` (src/luna_data_fabric/security.py). Read-only audit. No code changed.

## 1. Requirement conflict (decision required first)

The master prompt asks for a dashboard that stores Nobitex API credentials and reads private balances now. The project's approved specification says the opposite for the initial release:

- `docs/v2/REQUIREMENTS_SPECIFICATION.md` FR-SAFE-002 (MUST): initial release must not require API keys or private-account credentials.
- FR-SAFE-003 (MUST): never log credentials or secrets.
- FR-UI-002 (MUST): any initial dashboard/API must not expose trading or exchange-write actions.
- FR-UI-001 (COULD): read-only dashboard after runtime and event contracts stabilize.
- `docs/v2/EVALUATION.md`: "No private credentials or exchange write methods in initial release."
- `docs/v2/SYSTEM_MAPPING.md`: "No account balance, API secret, or private endpoint is required for the initial paper-only system."
- `feature/data-fabric-core` security policy: only public GET; path segments `/private`, `/account`, `/orders`, `/withdraw`, `/deposit`, `/cancel` are forbidden.

Consequence: implementing private credentials and a credential UI is a change to approved requirements, not an engineering task. It needs your explicit decision (see §8).

## 2. Current state by requirement

| Area | Status | Evidence |
|------|--------|----------|
| Public REST order-book | IMPLEMENTED (not live-validated) | `src/luna/nobitex_rest.py`; `docs/v2/NOBITEX_REST_ADAPTER.md` |
| Public WebSocket | NOT IN rebuild-v2; exists on `test/nobitex-live-connectivity` | `tools/nobitex_adapter.py`, `docs/NOBITEX_ADAPTER_STATUS.md` |
| Public URL allowlist and GET-only guard | IMPLEMENTED on data-fabric branch | `src/luna_data_fabric/security.py` (`PublicEndpointPolicy`) |
| API credential storage (encrypt at rest, mask, rotate) | NOT IMPLEMENTED anywhere | `git grep` for key/secret/encrypt/keyring returns nothing in `src/` |
| Private read-only account access | NOT IMPLEMENTED; forbidden by approved spec | §1 |
| Connection test, auth status, permissions display | NOT IMPLEMENTED | no endpoint or UI |
| Secure session and access control | NOT IMPLEMENTED | no HTTP server exists |
| Dashboard (any) | NOT IMPLEMENTED | `docs/v2/DELIVERY_STATUS.md` item 6 lists it as future work; no web framework in any branch |
| Portfolio overview (IRR, USDT, totals) | PARTIAL (data only) | `src/luna/portfolio.py` (SQLite, Decimal text, BEGIN IMMEDIATE) |
| Persistence of cycles | IMPLEMENTED | `src/luna/cycle_state.py` (`PaperCycleStore`, SQLite); `docs/v2/PAPER_CYCLE_STATE.md` |
| Atomic multi-asset reservation | IMPLEMENTED | `docs/v2/PAPER_PORTFOLIO.md` |
| Realized P&L classification | IMPLEMENTED | `src/luna/accounting.py` (REALIZED vs HOLD) |
| Unrealized P&L, daily/weekly/monthly ROI, drawdown, win rate, profit factor | NOT IMPLEMENTED | no module; no tests |
| Charts and CSV/PDF reports | NOT IMPLEMENTED | none |
| Configuration with audit log | PARTIAL | risk policy is typed (`RiskPolicy`); no config file, no change log |
| Event and decision log | PARTIAL | `docs/v2/REQUIREMENTS_SPECIFICATION.md` FR-ARC-001; JSONL archive exists on 1.6 |
| Monitoring and alerting | NOT IMPLEMENTED | only a health snapshot on another branch |
| Restart recovery of paper cycles | PARTIAL | SQLite persistence exists; restart tests and recovery policy incomplete |

## 3. Defects and gaps (security)

- **S1:** no secret handling at all. This is correct under the current spec, but any future credential feature needs a design first (key management, encryption, rotation, masking, least privilege).
- **S2:** the data-fabric guard blocks private paths by a substring list. A substring list is weaker than an explicit route allowlist. If private access is approved later, use an explicit allowlist of read-only routes and a per-route test.
- **S3:** no withdrawal, order, or deposit code exists. Good. Keep it that way; add a test that fails if any non-GET or write route is registered.

## 4. Dashboard architecture gap

- The architecture (`docs/v2/ARCHITECTURE.md`) says domain modules must not import HTTP clients, database drivers, or dashboard frameworks. A dashboard must sit above the persistence and reporting layer.
- Before a dashboard: a read-only query layer over SQLite and the JSONL archive, and a stable event schema (FR-ARC-001).
- Dashboard options were already rejected in favour of contracts first (`docs/v2/EXPLORATION_DECISIONS.md` §2.8).

## 5. Mathematical and analytics gaps

- Gross P&L, fees, and slippage are separate in `cycle_pricing.py` (`LegQuote`, `CycleQuote`), which is good.
- Missing: unrealized P&L (requires a valuation method for IRR and USDT; the spec says never mix them without an explicit conversion path), period ROI, drawdown, win/loss statistics, profit factor, capital utilization, break-even price, minimum profitable size, maximum executable size.
- Existing defects from the previous audit still apply: origin anchor lost (D1), pricer accepts one origin (D2), no fee source (D3), no per-leg liquidity (D4), no rounding inside pricing (D5).

## 6. Persistence

- Done: SQLite with Decimal text storage, transactions, idempotent reservations, cleanup on close.
- Missing: schema versioning and migrations, backup and retention, crash-injection tests, restart-recovery tests (validation scenario 25).

## 7. Prioritized roadmap (proposal)

1. Resolve the requirement conflict (§8). Nothing in §4–§6 changes that.
2. Fix D1 and D2 (origin anchor). Small, no live effect. Blocks every analytics item.
3. Add analytics on recorded data only: realized P&L by origin, route, leg count; daily and cumulative ROI; drawdown. Test with fixed fixtures.
4. Define the read-only dashboard contract (API response schemas) and build it on the query layer. No write routes. Add a route-inventory test.
5. Restart and crash recovery tests for the SQLite paper store.
6. Only if approved: credential design (§8 option B) before any code that touches a key.
7. Reporting (CSV first, PDF later), monitoring, and release gates (Stages 12–14).

## 8. Decisions required

- **Decision A (recommended):** keep the approved spec. No credentials, no private balances, no credential UI in the initial release. The dashboard shows paper and public data only.
- **Decision B:** amend the spec to allow read-only private balances. Requires a separate security design (key storage, encryption, rotation, masking, least-privilege permission check, no withdrawal permission) and a written amendment approved by you. Until then, no credential code is written.
- **Q1:** official Nobitex documentation and ToS (still blocking).
- **Q2:** canonical branch.
- **Q5:** approval to fix D1 and D2.
