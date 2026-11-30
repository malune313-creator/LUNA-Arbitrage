# Live readiness model (NEXUS G3 planning, 2026-11-29)

Status: PLAN ONLY. No key installed. No order path enabled. No live step approved.
Standing rules that apply: paper only until owner approval and independent review; no keys in the repo;
read-only first; fail closed; Render changes need owner approval.

## 1. Stages and gates
| Stage | What it allows | Entry evidence | Exit evidence | Approver |
|---|---|---|---|---|
| L0 Paper (current) | Public data, simulated trades, no keys | Done: 628 tests, paper ledger, journal | Live public data run (probe, recording) | — |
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
- L0: done. L1 to L4: not started. Owner has not approved L1.

## 7. Owner decisions needed to move
1. Approve or reject L1 (read-only key, security review).
2. Set the risk values in section 4.
3. Confirm the independent reviewer.
4. Confirm the host for live processes (the current Render setup has no persistent storage).

## 8. Maintenance
This file is updated at each gate. Each change records the date, the evidence and the approver.
