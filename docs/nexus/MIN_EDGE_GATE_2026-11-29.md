# Minimum-edge gate (2026-11-29)

Status: MECHANISM BUILT, value NOT SET. Default 0 (no behaviour change: a route still needs positive net profit).
Owner proposal under review: 0.3 % net edge after fees, rounding and depth walk.

## Mechanism
- `LUNA_MIN_EDGE_RATIO` (config `min_edge_ratio`), range [0, 1). Edge = net profit / stake.
- Applies to profitable routes only (net >= 0). Losing routes keep their path to the loss controls.
- Rule code: `BELOW_MIN_EDGE`.

## Assessment of 0.3 % (for owner decision)
- Consistency with the stress test: a stress test with an adverse move of X per leg over four legs costs about 4X.
  - X = 0.1 %: about 0.4 %, so 0.3 % would reject routes that the stress test would keep. Too strict for that X.
  - X = 0.05 %: about 0.2 %, so 0.3 % leaves a margin of about 0.1 %. Consistent.
- Frequency: a 0.3 % edge is rare on the observed markets (see the FX study: most edges are under 1 bp).
  Expect few trades. Lower risk, lower yield, and little data to learn from.
- Position in the pipeline: the value is applied after fee deduction, rounding and book-walk pricing,
  so "after fees, rounding and split" is already the basis. Check the rounding effect on recorded data.
- Verdict: reasonable as a conservative starting point, but only together with a stress-test size that
  is consistent with it (X about 0.05 %). Otherwise it is either too strict or it does not protect.

## Open
- Owner sets the value and the stress size together.
- Validate the chosen value on the recorded week before any step toward live (L1 to L3).
