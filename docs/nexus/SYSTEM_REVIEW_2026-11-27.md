# LUNA system review (NEXUS G2) — 2026-11-27

Scope: structure, data intake, optimisation, route building, paper execution, conflicts with
standing rules, and a comparison with publicly available Iranian arbitrage tools.
Branch: `mvp/paper-pipeline`. Paper only. No keys, no orders, no withdrawals.

## 1. Verdict

- Data intake: works (REST and WebSocket, freshness and reference checks, options snapshot every 6 h).
- Route building: works (two hubs, four-leg cycles per the owner's 2026-11-27 policy).
- Economics: computed with fees and order-book depth. Replays show negative net on observed snapshots.
- Paper execution: **blocked**. `min_quantity` is not published in any accessible official source.
  With it missing, zero markets are executable and no paper order can be created.
- The system is **not** fully complete. The gap is one missing rule, not missing code.

## 2. Status by component

| Component | State | Evidence |
|---|---|---|
| Public REST and WS feed | Working | `ws_feed.py`, `nobitex_rest.py`, diagnostic counters |
| Reference hub USDTIRT | Guarded | `CROSS_RATE_UNCONFIRMED`, fresh-reference gate |
| Options snapshot | Working, read-only | `exchange_snapshot.py`, `options_refresh.py` (6 h) |
| Rules gate | Fail closed | `mvp/rules.py`, zero executable markets |
| Owner rules document | Built, not loaded | `analysis/nobitex_options/owner_rules_2026-11-27.json` |
| Min notional | Live `minOrders` | DECISION-4: 500000 rial (50,000 toman), 0.5 USDT |
| Tick and step | Owner-stated | DECISION-3, OPERATOR_CONFIRMED, source recorded |
| Min quantity | **Missing** | Not in public response; no accessible official rule |
| Fees | Base tier | 0.25% rial, 0.13% USDT; tier and VIP unverified |
| Slippage and recurrence gates | Not wired | Only in `tools/paper_simulation` |
| Risk controls (kill switch, loss limits) | Wired | `RunControls` in service |
| Optimiser for trade size | Missing | Only sizing, no optimisation |
| Persistent storage | Missing | Render state is ephemeral |
| Latency measurement | Not done | Operator task |

## 3. Conflicts with standing rules (must be acknowledged)

1. **Precision as step and tick.** The standing rule says tick and step must not be inferred from
   decimal precision without authoritative evidence. DECISION-3 records the owner's statement as
   that evidence (OPERATOR_CONFIRMED). The public documentation does not state this meaning.
   The owner should acknowledge the exception in writing.
2. **Min notional change.** The 2026-11-23 decision (stricter of live and documented floor) is
   superseded by DECISION-4 (live value). The documented floor `SmallOrder` (3,000,000 rial,
   11 USDT) still exists in the docs. The owner should confirm which source is authoritative.
3. **Min quantity.** The rules gate requires it. It is not published, and it must not be derived
   from precision. This is a hard block, not a conflict.

## 4. Comparison with public Iranian arbitrage

- A public search found news about Iran's crypto market, Nobitex's role and volume drops after
  strikes. It did not find any public Iranian triangular-arbitrage tool, documented strategy, or
  published results.
- So a feature-by-feature comparison with named Iranian tools is **not possible from public
  sources**. Any such claim would be unverified and is not made here.
- What can be said from the structure of the market: four-leg cycles through the rial and USDT
  hubs are the pattern the owner describes. LUNA covers that pattern. Its main differences are
  explicit gates, fail-closed rules, and a paper-only boundary.

## 5. Weaknesses and what would fix them

| Weakness | Why it matters | Fix (needs owner approval where marked) |
|---|---|---|
| No min quantity | Nothing executes | Operator order-form check or written support reply |
| Two readers of the options envelope | Drift risk | Fixed: one envelope reader; `extract.py` uses the shared quote map and splitter |
| Snapshot baseline lost on restart | Diff empty after restart | Fixed in-process: refresher reloads the stored snapshot. Full history still needs persistent storage on Render (owner approval) |
| Slippage and recurrence not in live path | Route acceptance ignores execution risk | Wire with owner-set values (approval; values are currently synthetic) |
| No trade-size optimiser | Size is not chosen by expected net | Design after min quantity is known |
| Latency unmeasured | Freshness window is a guess | Operator measurement with a read-only script |
| Replays negative | No evidence of profit | Keep reporting as is; no profit claim |

## 6. Next steps (ordered)

1. Operator provides a dated, written source for min quantity per in-scope market, or confirms it
   is not available. Until then, nothing executes.
2. Owner acknowledges the two rule exceptions in section 3.
3. Owner decides on persistent storage and on wiring the slippage and recurrence gates.
4. Latency measurement is run and recorded.

## 7. What was not done

- No new trading or eligibility value was invented.
- No gate was wired without owner-set parameters.
- Official pages that were not on the allow-list were not fetched around.
