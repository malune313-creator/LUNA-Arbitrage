# LUNA rules, consolidated (NEXUS G2, 2026-11-28)

Single source for the operating rules. Where a rule conflicts with an older note, this file wins and the older note is marked superseded.
Status key: OWNER = owner decision on record. VERIFIED = official source with date. OWNER_PROVIDED = owner's number, source not checked. PENDING = needs owner action. DONE = implemented and tested.
Approval of this structure: PENDING owner. Nothing here is a profit claim.

## 1. Scope and safety (standing)
| Rule | Value | Status | Enforced in | Test |
|---|---|---|---|---|
| Market | Spot only. No futures, margin, leverage | OWNER | scope | — |
| Exchange | Nobitex only | OWNER | scope | — |
| Trading | Paper only. No keys, no orders, no withdrawals, no cancellations | OWNER | `paper_only_guard` | `test_paper_only_guard.py` |
| HTTP | GET only, hosts `apiv2.nobitex.ir` and `ws.nobitex.ir` | OWNER | guard | guard |
| Decisions | No LLM or AI in any calculation or decision. Decimal arithmetic for money | OWNER | code review | tests |
| Branch | Push only to `mvp/paper-pipeline`. Never change `main` | OWNER | process | — |
| Fail mode | Fail closed: any missing or uncertain input excludes the market | OWNER | gates | tests |

## 2. Markets and routes
| Rule | Value | Status | Enforced in |
|---|---|---|---|
| Hubs | IRT and USDT | OWNER | `paper_config`, `replay` |
| Cycle length | Three to five legs in the NEXUS design. Discover closed routes from listed spot pairs, with IRT or USDT as the accounting origin. | Owner clarification (2026-12-01), supersedes the four-leg-only rule | [NEXUS migration design](../v2/ARCHITECTURE.md#13-nexus-design-and-migration-on-the-current-luna-pipeline) |
| Last price | Reference only, never an executable price | OWNER | pricing uses bid and ask |

## 3. Minimums and tick, step
| Rule | Value | Status | Enforced in |
|---|---|---|---|
| Minimum order value | 500,000 rial (50,000 toman) and 0.5 USDT, from live `minOrders` | OWNER (DECISION-6, 2026-11-28); source VERIFIED on 2026-11-23 | `min_notional_floor`, `rules` |
| Documented floor 3,000,000 rial / 11 USDT | Removed. Superseded | OWNER (DECISION-6) | — |
| Tick and step | From `pricePrecisions` and `amountPrecisions` | OWNER (DECISION-3). PENDING written acknowledgement that this is an exception to the "no inference from precision" rule | `rules` (OPERATOR_CONFIRMED) |
| Minimum base quantity | Value-based: `min_quantity = 0`, and the value minimum applies | OWNER (DECISION-8), implemented, NOT deployed | `rules.VALUE_BASED_MINIMUM` |
| Derived base quantity | `ceil_to_step(min_notional ÷ reference_price)`, label `DERIVED_FROM_MIN_NOTIONAL`. Alternative to DECISION-8, requires fresh reference | OWNER (DECISION-5), implemented, disabled | `derived_min_quantity` |

Choice between DECISION-8 and DECISION-5: DECISION-8 is the active rule. DECISION-5 stays as code only.

## 4. Fees
| Rule | Value | Status |
|---|---|---|
| Base taker, IRT | 0.25% | VERIFIED (official page, operator copy, 2026-11-23) |
| Base taker, USDT | 0.13% | VERIFIED (same) |
| VIP and volume tiers | Not modelled | PENDING: operator checks account tier |
| Fee application | Per leg, on the output asset | OWNER |
| Maker fee | Not used (arbitrage takes liquidity) | OWNER |

## 5. Data freshness and integrity
| Rule | Value | Status | Enforced in |
|---|---|---|---|
| Reference price age (derived path) | At most 5000 ms | OWNER (DECISION-7) | `OWNER_MAX_REFERENCE_AGE_MS` |
| Per-decision freshness check | `decision_freshness` with reason codes | DONE in code, NOT wired | — |
| Order book age | Existing gate; limit in `paper_config` | OWNER | `data_quality` |
| Crossed or stale book | Rejected | OWNER | `data_quality` |

## 6. Request budgets (owner)
| Class | Limit | Status | Used |
|---|---|---|---|
| Order book (service ceiling) | 300 per minute, ceiling not target; poll every 1 s (about 60 per minute) | OWNER_PROVIDED (table, 2026-11-28; request to use maximum) | Yes |
| Private queries | 30 per minute | OWNER_PROVIDED | No |
| Spot order placement | 300 per 10 minutes | OWNER_PROVIDED | No (orders disabled) |
| Options refresh `/v2/options` | Once per 6 hours | OWNER | Yes; reports changes, does not change eligibility |

## 7. Execution and risk
| Rule | Value | Status | Wired |
|---|---|---|---|
| Slippage gate | Owner values | PENDING | NO |
| Recurrence gate | Owner values | PENDING | NO |
| Required latency | Operator input | PENDING (measurement) | NO |
| Kill switch and halts | Existing | DONE | YES |
| Audit log | Existing | DONE | YES |
| Per-cycle and aggregate capital caps | Config | DONE | YES |
| Paper allocation by wallet | Separate IRT and USDT budgets. Prefer one eligible route per wallet, then allow one additional route per wallet within its available balance and per-trade cap. Selected routes must use disjoint markets. | Implemented on the NEXUS branch | `hunter`, `discovery.plan_best`, `mvp.service` |
| Repeat paper route | A settled route can be selected again on changed, fresh books when remaining depth, current budget, profitability and risk checks pass. Deduplicate unchanged opportunities. | Implemented for the paper MVP | `mvp.service` |
| Fail-closed when a rule is missing | Zero executable markets | DONE | YES |

## 8. Recording, logs and retention
| Rule | Value | Status |
|---|---|---|
| Recordings | Public JSONL, one JSON object per frame | DONE |
| Manifest | Lines, bytes, SHA-256, time range per file | DONE |
| Journal | `run.json`, `journal.jsonl`, `summary.json`, `README.md` | DONE, not yet run on real data |
| Retention | 7 days; prune is dry run unless explicitly enabled | DONE |
| Storage on Render | Ephemeral today | PENDING owner decision |

## 9. Superseded decisions (do not use)
- 2026-11-23 "stricter of live and documented floor": superseded by DECISION-6.
- Documented floor 3,000,000 rial / 11 USDT: removed.
- DECISION-5 as the active minimum: replaced by DECISION-8 unless the owner chooses otherwise.
- Service total of 60 per minute (2026-11-28, earlier): superseded by the owner's request to use the maximum (ceiling 300).
- Private 30 per minute: superseded by the owner table (order status 300 per minute).

## 10. Owner actions pending
1. Approve this structure.
2. Acknowledge DECISION-3 (precision as tick and step) in writing.
3. Approve activation of the rules file (DECISION-8) on the service. The code gate is in place and default off: the owner adds an `owner_activation` block with `approved_by` and `approved_on` by hand.
4. Give slippage and recurrence values, or keep those gates off.
5. Confirm the Render workspace and whether storage is needed.
6. Confirm the `origin` repository location.
7. Check the account fee tier.
