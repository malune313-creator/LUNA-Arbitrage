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

## 9. Execution and acceptance model through the first capped live session

The stages below extend the paper migration in [Architecture §13](../v2/ARCHITECTURE.md#13-nexus-design-and-migration-on-the-current-luna-pipeline). This is a proposed execution contract. Acceptance records must cite the exact code revision, input evidence, configuration and observed outcomes.

| Gate | Inputs and output | Acceptance |
|---|---|---|
| L0 Paper | One listed cycle, retained public books, dated tick and step, the applicable minimums, and an explicit fee model. Emit a per-cycle decision and ledger result. | Pin the recording hash and rules version. Direct paper evaluation and replay agree on route, size, leg amounts, fees, residuals and reason. Record rejected and missing-data observations. A zero-trade result counts when the configured route was eligible for evaluation and reasons are traceable. |
| L1 Account read | Approved read scope, known account fee tier, balances, open orders and recent fills. Produce a timestamped reconciliation report per asset. | Reconcile available and reserved IRT and USDT, open-order commitments and unsettled assets against the account. Treat discrepancies or unknown scope as a halt. Verify adapter calls against an allowlist and test that mutating methods are unreachable. |
| L2 Dry-run intents | Same market and wallet policy, approved risk limits, plus simulated acknowledgements, fills and failures. Produce durable order intents and fill/reconciliation events. | Intent quantities and price bounds match paper calculations at the same timestamps. Fault tests cover partial fills, ambiguous timeouts, duplicate events, restarts and the kill switch. Capture outbound calls and verify that none reaches exchange order placement. |
| L3 First capped live session | L2 evidence, independent review, explicit owner approval, bounded markets and session duration, owner-set exposure and loss caps, a tested runbook and reconciled starting balances. | Start only under the signed scope. No order exceeds price, quantity or risk bounds. Match every fill and fee to account history, reconcile closing balances, and stop on unconfirmed state, a breached bound or the end of the session. Record no-op sessions too. |

### Durable order and cycle states

Each intent binds a cycle instance ID, route ID, leg index, market, side, quantity, acceptable price bound, wallet, input book IDs and timestamps, rules and risk versions, and the maximum reserved input. Use a unique intent ID, retain the exchange order ID when returned, and deduplicate applied fills by their exchange identity. Persist intent and reservation before attempting a send.

| Order state | Evidence and transition |
|---|---|
| Prepared | Intent and reservation are durable. Recheck book freshness, remaining depth and risk before the adapter call. |
| Submission unresolved | Submission was attempted or the process restarted at an ambiguous send boundary. Hold its reservation, block resubmission and reconcile open orders, historical orders and fills. |
| Open or partially filled | Save observed fills and fees. Keep the unfilled quantity reserved until terminal status. Only confirmed net inventory can fund a subsequent leg. |
| Filled, canceled or rejected | Reconcile executed quantity and fees before releasing remaining reservations. A canceled order may contain fills. |
| Reconciliation required | Halt new allocation for the affected exposure when order or fill history is ambiguous or confirmed inventory cannot safely complete the next leg. Follow the runbook for recovery and explicit resume. |

The cycle completes only after all confirmed legs and fees reconcile in the original accounting asset. Residual holdings remain visible and are excluded from realized cycle P&L until resolved. Maintain separate IRT and USDT balances. Prefer one eligible cycle per wallet, and allow a second only within available capital and market-depth limits. A restarted process reconstructs active reservations and unresolved exposure before admitting new cycles. Re-entry after settlement requires changed fresh market evidence and a new cycle ID.

### Required scenario evidence

| Scenario | Expected outcome |
|---|---|
| New opportunity on a stale or incomplete book set | Reject with a recorded reason before reserving or submitting. |
| First leg fills partially and the next leg falls below its minimum | Stop progression, retain confirmed exposure and enter reconciliation. |
| Order fills, acknowledgement is lost, and open-order lookup is empty | Recover through authenticated history. A duplicate submission is blocked while evidence is incomplete. |
| Duplicate fill or restart after committing the final leg | Apply balances and P&L once and reconstruct the same terminal state. |
| Kill switch during an active cycle | Block new intents. Reconcile active orders and apply only the cancellation and recovery procedures approved for the session. |

Owner decisions still open include the L1 access authorization, the initial L3 route and per-wallet limits, maximum open exposure, loss and slippage limits, session duration, the host and the independent reviewer. No values are inferred from the virtual wallet.

## 10. Maintenance
This file is updated at each gate. Each change records the date, the evidence and the approver.
