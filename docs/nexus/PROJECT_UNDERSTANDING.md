# LUNA — project understanding (NEXUS v4.2 first-call record, 2026-11-21)

> SUPERSEDED IN PART (2026-11-28). Placeholder constraints and the 0.1% fee in this record were replaced. Current rules: `docs/nexus/RULES_CONSOLIDATED_2026-11-28.md`; current status: `docs/nexus/STATUS.md`. Kept as a dated record.

Labels: **[CODE]** read from the repo; **[TEST]** from the suite (count in STATUS.md); **[DATA]** from the single recording; **[DOC]** from Nobitex public docs in `docs/`; **[WEB-2ndary]** from a secondary web source, not verified; **[UNVERIFIED]** not established.

## 1. What the project is
- Deterministic, paper-only arbitrage research on Nobitex spot, with IRT and USDT as anchor hubs. No keys, no orders, no withdrawals. No LLM in trade decisions. Decimal arithmetic. [CODE] `README.md`, `docs/14_STEP_PROJECT_STATUS.md`.
- Core question: whether closed conversion cycles (up to 4 legs under two hubs) stay profitable after fee, depth, freshness, latency and unwind risk. [CODE] `cycles.py`, `discovery.py`, `execution_eval.py`.

## 2. Architecture (39 modules in `src/luna`)
- **Market model:** `orderbook.py`, `market_registry.py`, `market_constraints.py`, `market_policy.py` (two-hub rule), `graph_builder.py`.
- **Data intake:** `nobitex_rest.py` (public REST, budget-limited), `nobitex_options.py`, `request_budget.py`, `recorder.py` (GET `/v3/orderbook/all`, hourly files). [CODE]
- **Gates before pricing:** `market_data_validation.py` (freshness, skew), `liquidity.py`, `leg_depth.py`, `data_quality.py` (liveness, content change, cross-rate quarantine, price-jump hold, denomination exclusion; required by `run_paper_session` unless `ungated=True`). [CODE]
- **Discovery and pricing:** `cycles.py` → `discovery.py` → `conversion.py` → `stepped_pricing.py` / `cycle_pricing.py` → `selection.py`. `slippage.py`, `break_even.py`. [CODE]
- **Admission and execution realism:** `constrained_admission.py`, `cycle_admission.py`, `cycle_execution_admission.py`, `execution_eval.py`, `recurrence.py`, `opportunities.py`. [CODE]
- **Paper runtime:** `paper_runner.py` (session), `portfolio.py` (SQLite ledger), `risk.py`, `risk_controls.py` (kill switch, halts, audit), `settlement.py`, `cycle_state.py`, `accounting.py`, `controls.py`, `monitoring.py`. [CODE]
- **Analysis:** `replay.py` (recording → gated discovery → execution evaluation, labels RECORDED → REPLAYED). [CODE]
- **Tests:** see `docs/nexus/STATUS.md` for the current count. Almost all use synthetic fixtures or mocked transports. [TEST]

## 3. Data actually observed
- One recording (28.8 MB / 27.5 MiB, `ceb88283-nobitex_books.jsonl`), not in the repo. [DATA]
- 524 symbols, all IRT or USDT quoted. [DATA] `docs/RECORDED_SNAPSHOT_ANALYSIS.md`
- `lastUpdate` changes on every poll; content is identical in ~47.7% of polls; 62 symbols never change. It is not a change signal. [DATA]
- Cross-rate: median deviation 0.23%; one persistent outlier (RDNT, about −46%) quarantined in tests. [DATA]
- Replay of 80 routes at 4 indices: 79 ACCEPTED under quiet-quote rules. latency changes profit on 32 of 80 routes (example: PUMP→USDT→JUP route: 92.48 at 0 ms, 88.46 at 5 s, 92.48 at 10 s). One route (PROVE>USDT>KAITO) is infeasible at 5 s. The non-monotonic 0/5/10 s pattern is an OPEN question, not a finding. Acceptance still means quiet quotes, not executability. [DATA + REPLAYED]

## 4. Exchange facts
- Public REST: `GET /v3/orderbook/{SYMBOL}` documented at 300/min; `GET /v3/orderbook/all` exists, its limit is not stated (M-17). [DOC]
- Public WebSocket (Centrifugo) is documented; frame envelope and fossil delta are not verified; no code exists. [DOC] `docs/NOBITEX_WEBSOCKET_SPEC.md`
- Public docs publish **no trading-fee schedule and no symbol constraints** (step, min, tick, the 1M_/100K_/1B_ unit prefixes). [DOC] `docs/api-verification.md`
- Trading fee: a third-party competitor page (Bitget academy, promotional) states "typically 0.2% to 0.35%" with no source. [WEB-2ndary] Treat as **UNVERIFIED**. The repo's placeholder fee is 0.1%.

## 5. Regulatory and operational context (Iran)
- Source: Al Jazeera article on Iran's crypto policy (URL dated 2026-02-27; page text says 27 Feb 2025; the date conflict is unresolved). [WEB-2ndary]
- Central Bank has broad authority over the crypto market; rial payments to exchanges were halted in Jan 2025 (per the article); exchanges were asked for reserve proof and real-time customer data access. [WEB-2ndary]
- Proposed daily price-move caps and a block on USDT buying if its price rises more than 4% in a day. These could cause trading halts and stale quotes on exactly the hubs LUNA uses. [WEB-2ndary]
- This is **not legal advice**. Whether automated arbitrage is permitted for the user, and under which terms, is **UNVERIFIED** and must be checked by the user or a qualified adviser.
- Nobitex terms of API use are recorded in `docs/research/NOBITEX_PROTOCOL.md` §6 (VERIFIED from the official terms): only documented endpoints; respond to 429; abuse can cause IP blocks; no explicit prohibition found on automated read-only research. Interpretation, not legal advice. [DOC]

## 5b. Observed granularity (measured from the recording, not official)
- Script: `analysis/observed_granularity.py`; output: `analysis/observed_granularity.csv`.
- 524 symbols are listed in every snapshot; 58 have an empty side in all 60 snapshots; 466 have quotes. [DATA]
- Observed price grid per symbol is the GCD of observed price differences. The true tick **divides** this value, so it is an upper bound on the true tick, not the tick itself. Example: BTCIRT shows 399 prices, all multiples of 10 IRT (true tick ≤ 10). [DATA]
- Observed quantity grid is the GCD of observed quantities. Same rule: the true step divides it. Observed minimum quantities are sample minima, not exchange minimums. [DATA]
- Consequence: pricing with these values would be a labeled approximation, never an official constraint.

## 6. What is still unknown (blocks any profit claim)
1. Trading fee (maker/taker) — needs Nobitex official schedule or account data.
2. Symbol constraints and unit prefixes — needs official source or account API.
3. Per-leg latency (M-11) — needs live timing or a long recording.
4. Multi-hour stability and persistence — needs S1 recording.
5. WebSocket frame format — needs one recorded frame sample.
6. Partial fills and queue position (M-14) — not modeled.
7. Legal and terms-of-service status for automated use — needs user review.

## 7. Implications for the plan
- S2 fee grid should include the competitor-cited upper value: use **0, 0.1%, 0.2%, 0.35%** rather than 0, 0.1%, 0.2%.
- Liveness and quarantine gates (S4) matter more under the halt risk in §5.
- Nothing in this document is a profit claim.
