# LUNA — document map

Start here. The single source of current status is `docs/nexus/STATUS.md`. The current project plan is `docs/nexus/PLAN_2026-11-25.md`.

Labels: **Current** = maintained and reflects the repo. **Contract** = a design or interface reference for code that exists. **Proposal** = not implemented, awaiting approval. **Evidence** = dated observation or source record; do not edit, add new dated files. **Historical** = superseded; kept for the record, not for decisions.

## Status and plans

| File | Label | Note |
|---|---|---|
| `nexus/STATUS.md` | Current | Single source of status, gates, owner items |
| `nexus/PLAN_2026-11-25.md` | Current | Phases, acceptance, owners |
| `nexus/OPERATOR_COMMANDS.md` | Current | Steps the operator runs on their own machine |
| `nexus/MVP_PLAN_2026-11-22.md` | Historical | MVP build plan; the MVP is built |
| `nexus/NEXT_STAGE_PLAN.md` | Historical | Superseded by PLAN_2026-11-25 |
| `nexus/EXECUTION_PLAN_2026-11-21.md` | Historical | Superseded |
| `nexus/REMEDIATION_PLAN_2026-11-21.md` | Historical | Items R-1 to R-6 completed |
| `nexus/AUDIT_TRAIL_2026-11-21.md` | Historical | Audit record of 2026-11-21 |
| `nexus/COMPLETION_STATEMENT_2026-11-21.md` | Historical | Record of 2026-11-21 |
| `nexus/PROJECT_STATUS_2026-11-23.md` | Historical | Marked superseded in the file |
| `nexus/PROJECT_UNDERSTANDING.md` | Historical | First-call record, 2026-11-21 |
| `PROJECT_MASTER_PLAN.md` | Historical | 14-stage governance; counts are historical |
| `14_STEP_PROJECT_STATUS.md` | Historical | Marked superseded in the file |
| `ISSUE_REGISTER.md` | Current | Issues with status and regression tests |
| `v2/DELIVERY_STATUS.md` | Historical | Marked superseded in the file |
| `INCREMENT_1_6_PACKAGE_REVIEW.md` | Historical | Review of 2026-11-08 package |

## Evidence (do not edit; add dated files instead)

| File | Note |
|---|---|
| `nexus/MARKET_RULES_EVIDENCE_2026-11-23.md` | Sources and field status for tick, step, minimums, fees, units; live observation of 2026-11-24 |
| `RECORDED_SNAPSHOT_ANALYSIS.md` | Analysis of the 2026-11-20 snapshot recording |
| `research/NOBITEX_PROTOCOL.md` | Verified public protocol facts, official docs commit `d5330f0` |
| `research/SOLUTIONS_ADDENDUM.md` | Resolution notes for blocking items, 2026-11-20 |
| `research/SKILLS_REVIEW.md` | Review of added skills, 2026-11-20 |
| `api-verification.md` | Endpoint verification table, 2026-11-20 |
| `../artifacts/nobitex/*.json` | Candidate rules (not executable) and API inventory |

## Unverified and runbooks

| File | Note |
|---|---|
| `UNVERIFIED.md` | Inputs and claims not established by a live or recorded source |
| `RUNBOOK_PAPER_CONTROLS.md` | Kill switch and paper controls |
| `RECORDER.md` | Read-only recorder usage |

## Contracts for implemented modules (Contract)

These describe code that exists under `src/luna/`.

| File | Module area |
|---|---|
| `v2/MARKET_CONSTRAINTS.md`, `v2/MARKET_REGISTRY.md` | Market metadata and minimums |
| `v2/MARKET_DATA_FRESHNESS.md`, `v2/LIQUIDITY_GATE.md`, `v2/SLIPPAGE_MODEL.md` | Feed and book gates |
| `v2/MARKET_GRAPH.md`, `v2/CYCLE_ADMISSION.md`, `v2/CYCLE_PRICING_CONTRACT.md`, `v2/VALIDATED_CYCLE_PRICING.md`, `v2/CONSTRAINT_AWARE_ADMISSION.md` | Graph and cycle pricing |
| `v2/PAPER_ADMISSION.md`, `v2/PAPER_CYCLE_STATE.md`, `v2/PAPER_PORTFOLIO.md`, `v2/RISK_GATE.md`, `v2/ACCOUNTING_PNL.md` | Paper path |
| `v2/NOBITEX_OPTIONS_CONTRACT.md`, `v2/NOBITEX_REST_ADAPTER.md` | Public Nobitex adapters |
| `v2/OPPORTUNITY_IDENTITY.md`, `RECURRENCE_POLICY.md`, `DISCOVERY_ENGINE.md`, `EXECUTION_EVALUATION.md` | Discovery and recurrence |
| `NOBITEX_WEBSOCKET_SPEC.md` | Public WebSocket: documented spec; frame envelope verified against recordings in the observer |
| `v2/CURRENCY_AND_CYCLE_CONTRACT.md` | Currency and cycle contract |

## Proposals and design work (not implemented)

| File | Note |
|---|---|
| `CHAINING_PROPOSAL.md` | Chained opportunities; needs approval before code |
| `v2/ARCHITECTURE.md`, `v2/SYSTEM_MAPPING.md`, `v2/REQUIREMENTS_SPECIFICATION.md`, `v2/EVALUATION.md`, `v2/MATHEMATICAL_MODEL.md`, `v2/EXPLORATION_DECISIONS.md`, `v2/EXTERNAL_PROJECT_RESEARCH.md`, `v2/RESEARCH_REGISTER.md` | Design baselines and drafts; check STATUS.md before relying on them |

## Code and data layout

- `src/luna/` — implementation (flat). `src/luna/mvp/` — paper service, web dashboard, feeds.
- `tests/` — pytest suite. Run: `PYTHONPATH=src:tests python -m pytest -q`.
- `tools/` — read-only recorder, observer, benchmark. Must never send trading requests.
- `analysis/` — dated evidence outputs and offline scripts. Do not edit the dated files.
- `deploy/` — service and environment templates. `render.yaml` — Render blueprint.
- `skills/nexus-v4.2/` — vendored governance methodology, reference only.
