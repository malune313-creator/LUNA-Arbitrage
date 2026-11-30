# LUNA research and build models (NEXUS G2 research, 2026-11-29)

Status: RECOMMENDATION ONLY. Not an approval. The owner selects the model and its thresholds.
Paper only. No orders, no keys.

## 1. External evidence (read this session)
- Mirage of triangular arbitrage in spot FX (arXiv 0812.0913, 2005 HSBC second-by-second data, five pairs, ~10.4 M points):
  94% of signals were under 1 bp; 95% lasted 5 seconds or less. Profit depends on a high fill rate: with realistic fills the
  break-even fill rate was about 80% in one scenario (1.5 bp loss per miss). Conclusion: a trader must beat other participants
  to an unfeasibly large share of prices to profit. Applies to LUNA as a warning, not as a proof for Nobitex.
- Atomic execution is not enough (arXiv 2410.11552, DeFi shared sequencers): atomicity can make the result worse, and the sign
  depends on per-leg failure probabilities. Relevant to LUNA's non-atomic four-leg cycle: failure of one leg is the main risk.

## 2. What this means for LUNA
- Expected edge per route is small and short-lived. Latency, depth and fill rate dominate, not the formula.
- Any model must measure route survival over time on recorded data before any profit claim.
- Stress tests (adverse move per leg, fees applied in full) are the right safety layer; they are not a profit model.

## 3. Build models
| Model | What it does | Strength | Weakness | Fit for LUNA now |
|---|---|---|---|---|
| M1. Batch snapshot screener | Prices all cycles on one consistent snapshot every N s | Deterministic, reproducible, simple to audit | Latency; stale between snapshots | Current design; good for paper |
| M2. Event-driven incremental graph | Re-prices only cycles touching a changed book | Lower latency, efficient | State sync and ordering complexity | Later, after M1 is validated |
| M3. Recorded-data research engine | Replays recordings, counts route survival after 1, 2, 5 s | Produces the missing evidence | Needs representative recordings | Must exist before any live step |
| M4. Hybrid (recommended) | M1 for screening, M3 for validation, stress test as gate, owner gates before any live | Matches the evidence and the owner rules | More pieces to keep consistent | Recommended |

## 4. Recommended sequence (owner approval at each step)
1. Confirm tick/step with operator evidence (DECISION-3) before any executable market.
2. Wire the stress test (per-leg adverse move, full fees) as a paper gate; owner sets the adverse-move size and minimum net profit.
3. Run M3 on a one-week REST recording: report survival rates at 1, 2, 5 s, and the fraction of routes that pass the stress test.
4. Decide on M2 only if M3 shows routes that survive long enough to be worth the latency cost.

## 5. Open questions for the owner
- Adverse-move size per leg (0.05%, 0.1%, 0.25% are candidates to compare on recorded data).
- Minimum net profit after all fees, per cycle.
- Whether paper results will be compared with real fills later (requires the operator's live evidence).
