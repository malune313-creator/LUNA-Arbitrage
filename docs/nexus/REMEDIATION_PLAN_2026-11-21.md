# Remediation plan — NEXUS G3 (2026-11-21)

> SUPERSEDED IN PART (2026-11-28). Placeholder constraints and the 0.1% fee in this record were replaced. Current rules: `docs/nexus/RULES_CONSOLIDATED_2026-11-28.md`; current status: `docs/nexus/STATUS.md`. Kept as a dated record.

Scope: paper-only. Approved by the user on 2026-11-21 (items R-1 to R-6 below).
Excluded: live trading, API keys, order placement (standing rules; need an explicit rule change and a separate G3 review).

Evidence labels: RECORDED (recording/record), REPLAYED, TEST (automated test), CODE (read in source), ESTIMATE, UNVERIFIED.

| ID | Item | Acceptance (test or measurement) | Status |
|---|---|---|---|
| R-1 | Risk controls mandatory in paper runner; loss-limit rule reachable on losing cycles | run_paper_session without controls raises unless ungated=True; losing cycle beyond ratio returns CYCLE_LOSS_LIMIT | in progress |
| R-2 | Freshness on the hunter path (now_ms, max book age) and on the USDTIRT reference (age and status) | stale or untrusted reference rejects every route that depends on it; hunter passes now_ms | pending |
| R-3 | Price-jump hold per market (MarketFeedGate) and multiplier-denomination exclusion (1K_/1M_) until verified | jump beyond threshold holds the market for N snapshots; 1K_/1M_ symbols rejected with DENOMINATION_UNVERIFIED; jump rate measured on the recording (RECORDED) | pending |
| R-4 | Bug fixes: ledger invariants and atomic validated save/load; sizing grid clamped in Decimal; missing book labelled INVALID_ROUTE; liveness rejects backwards clock; IncompleteRead counted as failure; 429 without backOff uses a minimum wait; REST budget on by default | one test per fix that fails before the fix | pending |
| R-5 | Paper-only regression guard (GET only, no key or signing strings, host allow-list); strengthen weak tests; add quarantine-release, plan_best-vs-brute-force and mid-apply tests | guard test passes; weak tests assert real values | pending |
| R-6 | Docs: one status source; correct counts, route numbers, E1-E3 status, unverified RDNT figures, broken README link, CI branch, pytest pin | grep finds no stale count; numbers match a test run | pending |

Deferred (need a separate approval, not in this plan): content-age guard on by default (changes admission of quiet hubs, D-02); hard spread gate (D-26: rejects most altcoin cycles); compact recording format; fee grid replay; API keys.

Verification: full test run; background replay of the recording with the new defaults, compared with the D-26 record; commit per item; push to mvp/paper-pipeline; a fresh independent reviewer reads the diff.
