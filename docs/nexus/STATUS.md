# LUNA — status (single source of truth)

Updated 2026-11-21 after the NEXUS remediation (plan: REMEDIATION_PLAN_2026-11-21.md). Other documents link here instead of repeating counts.

- Branch: `mvp/paper-pipeline` (paper only; no keys, no orders).
- Tests: 411 passed, 0 xfail. Test files: 62.
- Run: `PYTHONPATH=src:tests python3 -m pytest -q`.

## Gates in the paper path
| Gate | State |
|---|---|
| Feed gate (`MarketFeedGate`): warm-up, liveness, content (opt-in), cross-rate quarantine, price-jump hold, denomination exclusion | Required by `run_paper_session`; opt-out only with `ungated=True` |
| Risk controls (`RunControls`): kill switch, halts, cycle loss, daily loss, failure streak, audit | Required by `run_paper_session`; opt-out only with `ungated=True` |
| Cross-rate guard (deviation band from half-spreads; freshness and status of USDTIRT) | On in the hunter (5%) |
| Hard spread gate (`max_spread`) | Opt-in; off (rejects most altcoin cycles at 1%) |
| Book freshness on the hunter path (`HUNT_MAX_BOOK_AGE_MS`) | On |
| Cross-rate tolerance band | Half-spread band capped at 5% (tolerance at most 10% with the default guard) |
| Hunt session (`run_hunt_session`) | Records only; places no trades; no kill switch or loss limits (no trading path exists to protect yet) |
| Paper ledger (`apply_plan`) | Not wired to any runner; controls must be wired before it is |

## Evidence
- One recording of 5.5 minutes (60 snapshots), RECORDED. Not in the repo; sha256 b999e140… matches the window store. Path: /mnt/user-data/attachments/…/ceb88283-nobitex_books.jsonl.
- Replay record `analysis/hunt_record_2026-11-21.jsonl` (60 lines, 20 distinct routes, 58 snapshots with routes). Best unit-free return: IRT 1.245%, USDT 1.212%. RDNT: no routes.
- Largest snapshot-to-snapshot mid move in the recording: 2.8%. No move above 5%, so the jump hold has no evidence on this file.
- 1K_/1M_ markets are present in the recording and are excluded until their scale is verified.

## Known limits (recorded, not fixed)
- Price-jump hold does not catch slow drift (each mid is compared with the previous one).
- Denomination exclusion is prefix-only (`1K_`, `1M_`); other scale conventions are UNVERIFIED.
- `hunt_opportunities` defaults `now_ms=None`, which skips the age check; `run_paper_hunt` passes it.
- `RequestBudgetExceeded` is a RuntimeError, not a NobitexRestError (refusal is intentional; no caller in src or analysis).

## Not done (owner)
| Item | Owner | Blocks |
|---|---|---|
| Long recording (3–6 h or 30 days) | User | Persistence, latency, fee-grid replay |
| Fee and symbol constraints (S7) | User / Nobitex | Any profit wording; 0.1% fee is a placeholder |
| Fee-grid replay (0, 0.1, 0.2, 0.35%) with REPLAYED labels | Assistant | Needs long recording |
| Public-read latency measurement | Assistant (read-only) | Needs approval of run |
| Dashboard (E8) | Assistant | Needs approval of scope |
| API keys and live micro-test | User + rule change + G3 review | Excluded by standing rules |
| LICENSE | User (owner choice) | Redistribution |
| PR #5 (unrelated histories, 3 conflicts) | User approval | Merge to main |

## Not a profit claim
No profit is claimed. Results are per snapshot, on one 5.5-minute recording, with placeholder fees.
