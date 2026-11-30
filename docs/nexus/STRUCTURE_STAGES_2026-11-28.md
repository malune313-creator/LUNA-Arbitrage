# LUNA structure and stage status (NEXUS G2, 2026-11-28)

Sources, by strength:
- VERIFIED: official page or live public response, recorded with date.
- RECORDED_REPO: official docs copied into the repo at an earlier date (`docs/research/NOBITEX_PROTOCOL.md`).
- OWNER_PROVIDED: owner's statement, source not checked from this sandbox (cannot reach the exchange or the official docs page).
- DERIVED: calculated by LUNA from the above.

## 1. Request budgets: sources disagree, not yet reconciled
| Class | Owner (2026-11-28) | Repo copy of official docs | In use |
|---|---|---|---|
| Order book | 300/min (table) | 300/min; trades 60/min; 429 body with `backOff` | Service ceiling 300; poll 1 s (about 60/min) |
| Private queries | 30/min | Not recorded | No |
| Spot order placement | 300 per 10 min | Not recorded | No (orders disabled) |
Action: record the official page for each class with its date. Until then, the stricter value applies.

## 2. Stages (14-stage lifecycle)
| # | Stage | Status | Estimate | Note |
|---|---|---|---|---|
| 1 | System mapping | Done | 90% | `SYSTEM_REVIEW_2026-11-27.md`, this file |
| 2 | Research | Partly done | 60% | Official option fields and fees verified; budgets unreconciled; tiers open |
| 3 | Exploration | Done | 80% | Options explored (route, feed, rules, freshness) |
| 4 | Evaluation | Partly done | 55% | Alternatives for minimum (DECISION-5 vs 8) compared; slippage values open |
| 5 | Requirements and spec | Partly done | 65% | `RULES_CONSOLIDATED_2026-11-28.md`; owner approval pending |
| 6 | Modelling | Partly done | 60% | Cycle pricing and replay exist; execution model unverified |
| 7 | Architecture | Done | 75% | Modules listed below; several not wired |
| 8 | Engineering | In progress | 70% | Modules built; freshness 5 s wired 2026-11-29; slippage, recurrence, journal not wired |
| 9 | Validation | Partly done | 50% | 623 tests, mostly synthetic; no live check |
| 10 | Diagnosis and resolution | Ongoing | 70% | Defects found and fixed today: envelope, floor, budget, benchmark, refresher |
| 11 | Integration and system test | Not done | 15% | No live run; sandbox cannot reach exchange |
| 12 | Optimisation | Not started | 5% | No trade-size optimiser; latency unmeasured |
| 13 | Completion and release | Not started | 0% | Needs G3 gate and owner approval |
| 14 | Monitoring and maintenance | Partly done | 35% | Status page and logs exist; not verified on Render |

Overall: simple mean of the 14 stage estimates = 730 / 14 = 52.1% (stage 8 moved 65 to 70 on 2026-11-29 after the freshness wiring), reported as about 52%. The earlier figure of 55% was not reproducible from these estimates and is withdrawn. These are self-assessed estimates, not measured. Paper-trading readiness on real rules: no reproducible figure; not stated.

## 3. Modules and wiring
| Module | Built | Wired in live path | Notes |
|---|---|---|---|
| REST and WebSocket feed | Yes | Yes | Public GET only |
| Request budget | Yes | Yes | Ceiling 300; poll 1 s (about 60/min) |
| Rules gate | Yes | Yes | Zero executable markets without rules file |
| Min order value (DECISION-6) | Yes | Yes | 500,000 rial / 0.5 USDT |
| Value-based minimum (DECISION-8) | Yes | Only if rules file is deployed | Not deployed |
| Derived minimum (DECISION-5) | Yes | No | Disabled |
| Reference freshness 5 s (DECISION-7) | Constant | No | Recorded only |
| Per-decision freshness (5 s) | Yes | Yes (2026-11-29, owner approved) | Hunt max age 5000 ms; decision-time check |
| Slippage and recurrence gates | Modules only | No | Values not given |
| Fee application | Yes | Yes | Base tier; tiers open |
| Options refresh (6 h) | Yes | Yes | Reports only |
| Kill switch, halts, audit | Yes | Yes | Existing |
| Recorder, manifest, retention | Yes | No (manual job) | Needs Render job |
| Decision journal | Yes | No (manual run) | Tested on synthetic data |
| Latency benchmark | Yes | No (manual run) | Pacing 60/min (benchmark tool) |
| Rate policy classes | Yes | Public only | Private and order unused |
| Order guard (30/60 s with 300/600 s) | Yes | No (orders disabled) | Prepared, tested; 10-min cap never binds first |

## 4. Owner items that block progress
1. Reconcile the request budgets with official pages (or accept owner values as policy).
2. Approve this structure and the consolidated rules.
3. Acknowledge DECISION-3 in writing.
4. Approve rules-file activation (DECISION-8), with an explicit owner flag in the file (proposed).
5. Give slippage and recurrence values, or keep them off.
6. Choose Render workspace and storage; approve running recorder and journal jobs.
7. Confirm `origin` location and account fee tier.

## 5. What is not claimed
No profit. No live trading. No verification of owner numbers from this sandbox.
