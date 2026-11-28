# Structure review, 2026-11-28 (NEXUS G2)

Method: every module in `src/luna` mapped to its tests and to its users in `src`; write paths searched
(`POST`, orders, cancel, withdraw, keys); full suite run (623 passed). This is a code-and-test review, not a live test.

## A. Complete in the live path (code, tests and wiring all present)
- Public REST feed `/v3/orderbook/all`, sliding request budget (ceiling 300/min, poll 1 s).
- Rules gate `load_verified_rules`: fail closed; all four rules and a source required.
- Min order value (DECISION-6): 500,000 rial / 0.5 USDT, enforced in pricing and normalisation.
- Value-based minimum (DECISION-8): built; gate closed until the owner adds `owner_activation`.
- Fee application per leg on the output asset (base tier only).
- Data-quality gate, paper ledger, paper hunt, read-only dashboard with token.
- Kill switch, halt store, audit log (`risk_controls`).
- Options refresh every 6 h (reports only).
- No write call to the exchange exists in `src` or `tools` (checked by search and by the paper-only guard test).

## B. Built but not wired (complete as code, not active)
- Per-decision freshness (`decision_freshness`): needs owner approval to wire.
- Slippage and recurrence gates: modules exist; values not given.
- Derived minimum (DECISION-5): disabled by design.
- Order placement guard (`rate_policy.OrderPlacementGuard`): prepared; orders disabled.
- Recorder, manifest, retention, journal, latency benchmark: run manually; no Render job yet.

## C. Orphan modules (no user in `src`; not part of the live path)
- `validated_pricing.py`: no user anywhere (its docstring promises freshness-gated pricing that nothing calls).
- `monitoring.py`, `break_even.py`, `cycle_admission.py`, `cycle_execution_admission.py`: no user in `src`; listed in PROJECT_UNDERSTANDING only.
- `data_log.py`, `journal.py`: used by tools and runbook, not by the service.
- Decision: wire, or delete with owner approval. Not changed in this review.

## D. Not complete, and not verifiable from this sandbox
- Live REST and WebSocket behaviour from the deployment network: never tested (sandbox returns 403).
- Official request-limit pages: not verified (owner table only).
- VIP fee tiers: not verified; base tier only.
- Test suite: synthetic data; no profit evidence.
- Stage percentages in STRUCTURE_STAGES: self-assessed.

## E. Known weaknesses found in this review
- `execution_blocked_reason` is set only when no rules exist at all. A rules file where every market is gated shows no block reason, although nothing is executable. Low risk (no execution exists), but the status text should say it. Not changed.
- Historical docs from 21 to 23 November still contain placeholder warnings and superseded figures. They need a "superseded" label. Not changed.

## Verdict
The code paths that exist are complete and tested. What is missing is (1) live verification, (2) owner decisions that gate wiring, and (3) a decision on the orphan modules.
