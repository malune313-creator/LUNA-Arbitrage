# Live readiness model (NEXUS G3 planning, 2026-11-29)

Status: L0 paper acceptance in progress. The long-term goal is automatic spot arbitrage under the staged controls below. L1 through L4 await their respective approvals.
Standing rules that apply: paper only until owner approval and independent review; no keys in the repo;
read-only first; fail closed; Render changes need owner approval.

## 1. Stages and gates
| Stage | What it allows | Entry evidence | Exit evidence | Approver |
|---|---|---|---|---|
| L0 Paper (current) | Public data, simulated trades, no keys | Paper ledger, journal and completed offline checks | Isolated paper run with dated rules and retained public input, with results recorded including zero eligible opportunities | — |
| L1 Read-only account | Balances and open-state reads with a read-only key | Owner approval; security review of key handling; L0 live evidence | Balances match the ledger's starting point; no write call observed | Owner + security review |
| L2 Dry-run live | Real-time order intents computed and logged, nothing sent | L1 passed; risk config approved; kill switch tested | Intents match paper results; no unintended send in test | Owner |
| L3 Micro-live | Real orders, hard cap per trade and per day, owner-set | L2 passed; independent review documented; unwind model; incident runbook | Capped run with reconciled balances and no halt failures | Owner + independent qualified reviewer |
| L4 Scaled | Larger caps | L3 review over a defined period | Owner decision on each cap change | Owner |

Each step needs a written owner approval. NEXUS cannot approve or authorize any step.

## 2. Key handling model (for L1 and later)
- L1 uses a read-only key only. No trading permission on that key.
- Keys live only in the host's secret store or environment, never in git, logs or dashboards.
- The key is masked in every output. Rotation procedure written before L1.
- IP allowlist on the exchange side, if the exchange offers it.
- L3 needs a separate trading key with a documented, reviewed scope; it is not created before L3 approval.

## 3. Dashboard model (for real-market monitoring)
- Connection health: REST and WebSocket status, last-message age, reconnects.
- Data freshness: book age against the 5 s rule, stale rejections count.
- Decisions: allowed, rejected by rule, with reason (existing `rule` field).
- Account (from L1): balances and their match to the ledger; discrepancies flagged.
- Risk state: kill switch, halts, daily and per-cycle loss usage against owner limits.
- Intents (from L2): what would be sent; for L3, what was sent and what filled.

## 4. Risk controls (owner sets values)
- Kill switch: file and command, blocks new orders, cancels open ones (L3).
- Daily loss limit and per-cycle loss limit: owner values, fail closed when missing.
- Consecutive failure halt: owner value.
- Maximum exposure and maximum order size: owner values.
- Data freshness: 5 s (DECISION-7).
- Halt resume: manual only.

## 5. Evidence required before L3
- Measured latency on the host (benchmark), recorded with date.
- Recording of at least one week of public data and survival results.
- Verified tick, step and minimum for every market to be traded (DECISION-3 resolved).
- Unwind model for partial fills and leg failure, tested in simulation.
- Written incident runbook: how to stop, how to read logs, how to reconcile balances.
- Independent review record.

## 6. Current status
- L0: implementation and public-data probes are in place. The isolated acceptance run with verified rules is open. L1 through L4 remain at planning. The owner has confirmed the automatic trading objective and has not approved account access or live order activation.

## 7. Owner decisions needed to move
1. Approve or reject L1 (read-only key, security review).
2. Set the risk values in section 4.
3. Confirm the independent reviewer.
4. Confirm the host for live processes (the current Render setup has no persistent storage).

## 8. Automatic execution research, 2026-12-01

- [Official spot order creation](https://apidocs.nobitex.ir/spot_trade/%D8%AB%D8%A8%D8%AA-%D8%B3%D9%81%D8%A7%D8%B1%D8%B4-%D8%AC%D8%AF%DB%8C%D8%AF-%D8%A7%D8%B3%D9%BE%D8%A7%D8%AA) distinguishes submission from execution. The eventual executor advances a leg only on reconciled fills and fees. A partial fill must use confirmed net inventory and trigger the existing halt or reconciliation policy when the next leg cannot satisfy its constraints.
- [Official order status](https://apidocs.nobitex.ir/spot_trade/%D9%85%D8%B4%D8%A7%D9%87%D8%AF%D9%87-%D9%88%D8%B6%D8%B9%DB%8C%D8%AA-%D8%B3%D9%81%D8%A7%D8%B1%D8%B4) limits lookup by `clientOrderId` to open orders. Creation documents uniqueness among open orders. Persist intent before send and keep the exchange order ID when returned. If submission times out and open-order lookup is empty, reconcile with order and fill history before retrying. An empty lookup alone cannot establish that the submission failed. L2 should test a filled order with a lost acknowledgement and verify one intent produces at most one submitted order.
- [Official fees](https://nobitex.ir/pricing/) describe charging the asset received and volume-dependent pricing. Base taker rates are 0.25% for rial markets and 0.13% for USDT markets. Actual account tier, fee rounding and per-fill fee need reconciliation at the appropriate gate.
- [Official API key guide](https://apidocs.nobitex.ir/api_key/api-key-guide) informs the account-read scope review. L1 must reconcile observed balances without market mutations. L2 must verify intent parity, pricing bounds, duplicate suppression and partial-fill handling with a simulated adapter before live approval.

## 9. Maintenance
This file is updated at each gate. Each change records the date, the evidence and the approver.
