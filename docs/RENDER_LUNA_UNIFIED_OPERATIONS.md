# LUNA on Render — Unified Operations Contract

- Document ID: LUNA-OPS-RENDER-001
- Revision: 1.0 (proposed for review)
- Assessment date: 2026-11-27
- Governance baseline: NEXUS v4.2.0 + LUNA 14-stage engineering lifecycle
- Repository: `malune313-creator/LUNA-Arbitrage`
- Branch under change: `nexus/render-unification`
- Scope: Render deployment, read-only dashboard/API, public Nobitex market feed, paper/synthetic separation

## 1. Outcome and hard boundaries

Create one traceable operating model for LUNA's Render services while preserving their distinct purposes.

**In scope**
- Common repository and version/release traceability.
- Consistent dashboard API authentication and HTTP security headers.
- Separate process liveness and market-data readiness probes.
- Explicit environment labeling in the dashboard.
- Deployment, recovery, and evidence runbook.

**Out of scope**
- Live order placement, cancellation, modification, withdrawal, or transfers.
- Private-account API integration.
- Combining synthetic rules/books with the primary paper engine.
- Changing market fees, tick, step, minimum quantity, slippage, recurrence, or risk limits without authoritative evidence and owner approval.
- Creating paid databases, persistent disks, or changing the Render plan without explicit cost approval.

## 2. Observed deployment baseline

Observed from the connected Render workspace on 2026-11-27:

| Service | Render ID | Role | Branch | Plan / region | Start command |
|---|---|---|---|---|---|
| `LUNA-arbitrage mvp` | `srv-dc122ghksfps73fj5o10` | Primary public-feed paper engine and dashboard | `mvp/paper-pipeline` | Free / Frankfurt | `LUNA_DASHBOARD_PORT=$PORT python -m luna.mvp all` |
| `luna-sim` | `srv-dc4cl515efls73e5lvog` | Isolated simulation using live public feed and synthetic rules | `mvp/paper-pipeline` | `1c-2g` since 2026-11-29 16:58 UTC (owner change); was Free / Frankfurt | `python tools/paper_simulation/render_sim.py --state-dir /tmp/luna-sim --port $PORT --dashboard-token $LUNA_SIM_TOKEN --feed-mode ws` |

Both services had one instance, auto-deploy enabled, and no HTTP health-check path configured at inspection time. The latest observed deploys were live. The two services point to the same repository branch, but run different commands and maintain separate process state.

The Render workspace returned no Postgres instances. A persistent-disk attachment was not independently verified by the available service-detail response. The simulation command explicitly writes its state under `/tmp/luna-sim`; that location is not a persistence guarantee.

## 3. Canonical service responsibilities

### 3.1 Primary service — `LUNA-arbitrage mvp`

- Sole canonical paper-engine service for the current deployment baseline.
- Reads public market data only.
- Loads only operator-verified market rules when configured.
- If verified rules are absent, the engine must report a blocking reason and must not make a market executable by inference.
- Its paper ledger and status are not a live account, order, or profit record.

### 3.2 Simulation service — `luna-sim`

- Validation/simulation sandbox only.
- Uses the public Nobitex feed but injects synthetic market rules and simulation-only slippage/recurrence constraints.
- Its status must retain the `SIMULATED RULES` label and an explicit non-executable statement.
- Its state, trades, and outputs must never be merged into the primary service ledger or treated as market-rule evidence.

### 3.3 Integration rule

Unification means common contracts, source revision, security, observability, and release governance. It does **not** mean sharing a ledger, copying synthetic rules into the primary service, or claiming both services are one runtime. A later shared data store requires a separate design, migration, backup, and cost decision.

## 4. Implemented code contract in this change

### LUNA-SEC-01 — Dashboard API authentication

- The static HTML shell at `GET /` contains no private status or ledger data and can be loaded without a token.
- `GET /api/status` and `GET /api/trades` require `Authorization: Bearer <token>` when a dashboard token is configured; `X-LUNA-Token` is an alternative header.
- API query-string credentials are rejected.
- The dashboard reads the legacy one-time `?token=` value, stores it in tab-scoped session storage, removes it from the address bar/history, and uses the Authorization header for API requests.
- No secret value is committed to the repository or returned by the status API.
- The user must rotate any token that was previously shared in a URL or chat. This code change does not rotate Render environment secrets.

### LUNA-OPS-02 — Health endpoints

- `GET /healthz`: process liveness only. It returns 200 while the HTTP process is responsive.
- `GET /readyz`: data readiness. It returns 200 only when a recent running status and a recent market snapshot exist; otherwise it returns 503.
- The readiness age threshold is at least 30 seconds or four configured poll intervals, whichever is larger.
- A readiness response is not proof of verified market rules, profitable opportunities, or live-trading readiness.

### LUNA-DATA-04 — Critical reference completeness

- When operator-verified market rules are loaded (and the paper hunter can evaluate routes), a WebSocket snapshot is eligible only when it contains at least `ws_min_books` fresh books **and** a fresh `USDTIRT` reference book. With no verified rules, no routes are eligible and the reference requirement does not force unnecessary REST polling.
- If the reference is absent, the service falls back to one complete REST `/v3/orderbook/all` snapshot instead of passing a partial WS set to the cross-rate guard.
- The fallback reason is exposed in status as `feed.ws_fallback_reason` (`INSUFFICIENT_FRESH_BOOKS` or `MISSING_USDTIRT_REFERENCE`).
- This does not weaken the cross-rate gate. If the REST snapshot also lacks the reference or another required pair, the opportunity remains rejected.

### LUNA-UI-03 — Runtime mode labeling

- The dashboard runtime chip is populated from the service's status label.
- `PAPER ONLY` and `SIMULATED RULES` remain visibly distinct.
- An unblocked engine is labeled `PAPER ONLY`, not `LIVE ENABLED` or `EXECUTION ENABLED`.
- The page continues to render values from the status/trades API; no profitability or readiness metric is invented.

## 5. Render-side configuration still requiring dashboard action

The connected Render tool can inspect services, deploys, logs, metrics, and update environment variables, but the available integration does not expose a direct service-settings update operation for `healthCheckPath` or persistent-disk attachment.

For each web service, set the Render **Health Check Path** to:

```text
/healthz
```

Do not set it to `/readyz` for the platform restart probe: a temporary exchange/data-feed outage should be visible as not-ready without necessarily causing a restart loop.

Environment variable names (values remain secret and must not be committed):
- Primary service: `LUNA_STATE_DIR`, `LUNA_DASHBOARD_TOKEN` and its existing risk/feed settings.
- Simulation service: `LUNA_SIM_TOKEN` (the start command passes it to the simulation process).

Do not replace all environment variables. Any token rotation should be performed by replacing only the corresponding token variable and then using the normal Render deploy flow.

## 6. Storage and cost decision

The current services use the Free plan. Render documents persistent disks as available to paid web services, private services, and background workers; without a persistent disk, the service filesystem is ephemeral. The current workspace had no Postgres instances.

Therefore:
- No paid disk or database was created in this change.
- Do not treat `/tmp` or an unverified state path as durable storage.
- Before enabling persistent history, choose between a paid persistent disk and managed Postgres using a separate cost, backup, retention, restore, and data-schema review.
- Until then, the dashboard must be described as an ephemeral paper/simulation environment, not a durable trading journal.

## 7. Acceptance and verification contract

| ID | Check | Expected result |
|---|---|---|
| SEC-01 | API request without Authorization header | 401 |
| SEC-02 | API request with wrong bearer token | 401 |
| SEC-03 | API request with token in query string only | 401 |
| SEC-04 | API request with valid bearer token | 200 |
| SEC-05 | POST/PUT/PATCH/DELETE/OPTIONS | 405 |
| OPS-01 | `/healthz` | 200 while process responds |
| OPS-02 | `/readyz` before first snapshot | 503 |
| OPS-03 | `/readyz` with fresh running status and snapshot | 200 |
| OPS-04 | `/readyz` with stale status/snapshot | 503 |
| DATA-01 | Fresh WS set is missing `USDTIRT` | Full REST snapshot is used |
| DATA-02 | Fresh WS set includes `USDTIRT` and meets minimum count | WS snapshot may be used |
| DATA-03 | REST snapshot also lacks required cross-rate input | Route remains rejected; no bypass |
| UI-01 | Primary service status | Runtime label remains `PAPER ONLY` |
| UI-02 | Simulation service status | Runtime label remains `SIMULATED RULES`; execution remains blocked |
| INT-01 | Both services use the same commit | Deploy metadata confirms identical source revision |
| INT-02 | No private/write exchange capability added | Code review and paper-only tests pass |

CI must pass on the change branch before merging. After merge, Render auto-deploy is expected from the configured branch; do not trigger a redundant manual deploy. After deployment, inspect the actual deploy status, startup logs, HTTP probes, and API authentication behavior on both services.

## 8. NEXUS 14-stage trace

| Stage | Current disposition | Evidence / exit condition |
|---:|---|---|
| 1 System Mapping | Observed | Two service roles, commands, branch, plan, region, and state separation recorded |
| 2 Research | Observed / bounded | Render official health-check, environment, rollback, and disk docs reviewed |
| 3 Exploration | Completed for this bounded change | Preserve two roles; do not collapse synthetic and primary service |
| 4 Evaluation | Selected | Common API/auth/health contract is lower-risk than a new shared runtime or paid datastore |
| 5 Requirements & Specification | Specified | SEC-01, OPS-02, UI-03 and acceptance matrix |
| 6 Modeling | Specified | Liveness vs readiness; primary vs synthetic; auth boundary |
| 7 Architecture Design | Specified | Shared code contracts; isolated process state; no cross-ledger writes |
| 8 Engineering | Implemented on change branch | `web.py`, `dashboard_page.py`, `mvp/service.py`, focused tests |
| 9 Validation | Pending CI | GitHub Actions test matrix must pass |
| 10 Problem Diagnosis & Resolution | In progress | Query-token exposure and always-200 health semantics addressed in code; Render settings remain |
| 11 Integration & System Testing | Not run | Both live services must be tested after deployment |
| 12 Optimization | Deferred | Requires representative load/soak data |
| 13 Completion & Release | Pending review/merge/deploy | CI, review, merge, successful Render deploy and rollback evidence |
| 14 Monitoring & Maintenance | Partially specified | Logs/metrics and readiness endpoints; durable storage and alerting remain |

## 9. Work package and change record

- `WP-SEC-01`: bearer-authenticated data API and URL-token cleanup.
- `WP-OPS-02`: separate liveness/readiness probes.
- `WP-UI-03`: explicit runtime mode and paper-only wording.
- `WP-DOC-04`: deployment topology, cost boundary, and operational runbook.\n- `WP-DATA-05`: require the USDTIRT reference before accepting a WebSocket snapshot; fail over to REST otherwise.

Change classification: reversible application-code change on a separate branch. No Render plan, environment secret, service deletion, disk, database, trading rule, or exchange permission was changed.

Rollback: revert the change commit or roll back both services to their previous successful deployment. Because both services auto-deploy from the same branch, deploys must be checked on both services after merge.
