# Review of newly added skills against LUNA

Date: 2026-11-20
Skills reviewed: `anthropic-skills:exchange-api-client`, `anthropic-skills:trading-risk-controls`.
Scope: paper-only, public-data-only release (approved option A in `docs/AUDIT_SECURITY_DASHBOARD.md`).

## 1. exchange-api-client

| Skill requirement | LUNA status | Action |
|---|---|---|
| Gate 1: verify every endpoint against official docs; record in `docs/api-verification.md` | Done for REST orderbook, WS channels, options, public trades, rate-limit body (source: nobitex/docs-api @ d5330f0) | Create `docs/api-verification.md` from `docs/research/NOBITEX_PROTOCOL.md` |
| Gate 2: secrets from env, `.env.example` | No keys in scope (spec FR-SAFE-002) | Not applicable; do not add credential loading |
| Package layout with `orders.py` gated by `TRADING_ENABLED` and `confirm=True` | Out of scope: spec prohibits order placement and write methods | **Do not create `orders.py`.** Enforce absence with a route/method inventory test instead of a disabled flag |
| Read/write separation | Already read-only (REST and WS adapters are GET or subscribe only) | Keep; add the inventory test |
| Rate limits enforced before request | `request_budget.py` (sliding window) exists; not wired to documented limits | Configure orderbook budget at 300/min and trades at 60/min per docs |
| Retry only safe reads, exponential backoff | No retry policy | Add read-only retry; honour `backOff` for `TooManyRequests` (issue I7) |
| Client-side order IDs | N/A (no orders) | Not applicable |
| Clock offset check | Freshness uses exchange and local timestamps (`validate_book_freshness`) | Keep; no signing, so offset check is not required |
| Response shape validation: **unknown fields raise** | Official terms say extra fields may appear and clients should not fail on them | **Conflict.** Keep strict on missing required fields; ignore unknown fields (documented in terms, `source/terms/index.html.md` line 25). Record as deliberate deviation |
| Mock server with documented shapes | Partially: fixtures exist in tests | Add a fixture file per documented response shape |
| Live read-only test after user approval | Not run | Ask for approval before running |

## 2. trading-risk-controls

| Skill requirement | LUNA status | Action |
|---|---|---|
| Deny by default; missing values fail | `RiskPolicy` requires explicit limits; missing policy returns HOLD (`risk.py`) | Keep |
| Limits set by user; defaults most restrictive | Limits are constructor args; no config file | Add validated config file; missing or invalid limit stops startup |
| Kill switch (file or env), blocks new work, logs reason, manual resume only | **Missing** | Implement file-based kill switch checked on every decision. For paper: cancels open paper reservations, not exchange orders |
| Per-cycle loss limit including fees and slippage | Partially: `max_cycle_capital` caps size, not loss | Add max-loss-per-cycle check on `CycleQuote` (net loss vs allocated capital) |
| Daily loss limit with human reset | **Missing** | Compute from SQLite P&L by UTC day; halt until manual reset |
| Consecutive failure halt | **Missing** | Count consecutive rejected or failed paper cycles; halt at configured N |
| Position and exposure limit | Present (`max_total_capital`, `max_asset_exposure`) | Keep |
| Data freshness | Present | Keep |
| Depth check | Present (liquidity and step-aligned pricing; per-leg depth still D4) | Complete D4 |
| Duplicate guard by cycle ID | Present (`OpportunityInstance` identity, `cycle_state`) | Keep |
| Every decision logged, JSON lines, append-only, no secrets | JSONL archive planned, not built | Build audit log with decision, rule, inputs, outcome |
| Dry-run uses same code path as live | Paper session is the only path (no live path exists) | Keep single path; note live is out of scope |
| Runbook for kill switch, log reading, reset | Missing | Write after kill switch exists |
| Tests per rule (pass and fail), kill switch cancels with fake client, stale rejection, forced loss streak, dry-run never calls order placement | Partial (stale and depth tested) | Add the missing tests |

## 3. Anti-patterns check
- Limits only in comments: none found; all current limits are enforced in code.
- Automatic resume after halt: not implemented yet; must be manual by design.
- Logs with secrets or signatures: no secrets exist in scope.
- Starting live before dry-run review: live is out of scope; no live path.

## 4. Decisions
1. Adopt the risk-controls skill for paper mode: kill switch, daily and consecutive-loss halts, per-cycle loss limit, audit log, runbook. Recommended and does not conflict with the spec.
2. Do not adopt the order module from exchange-api-client. It conflicts with FR-SAFE-002 and FR-UI-002. Keep read-only.
3. Accept the terms-based deviation: ignore unknown response fields, reject missing required ones.

## 5. Next implementation order (paper-only)
1. `docs/api-verification.md` from the verified protocol research.
2. Config file with validated limits, failing closed on missing values.
3. Kill switch and manual halt state persisted in SQLite.
4. Daily-loss and consecutive-failure halts with tests.
5. Per-cycle max-loss check.
6. Audit log (JSONL) of every decision, with a reconstructable cycle record.
7. Route and method inventory test showing no write capability.
8. Runbook.
