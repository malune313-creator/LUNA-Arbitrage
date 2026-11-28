# DECISION-7 — Maximum reference-price age (owner, 2026-11-28)

Owner decision: the reference price used for the derived minimum (DECISION-5) must be at most **5 seconds old**.
Value: `max_reference_age_ms = 5000`. Code: `OWNER_MAX_REFERENCE_AGE_MS` in `src/luna/mvp/derived_min_quantity.py`.

## Status
- Recorded. Not active in production.
- Activation still needs: (1) a written source for `min_quantity` or owner acceptance of DECISION-5, (2) the per-decision freshness check in the service (not built), (3) the operator's latency and WebSocket interval measurements to confirm 5 s is achievable.

## Notes
- The derived minimum changes little within a few seconds, so the window mainly bounds the derived value's accuracy. The order-book gate remains the primary freshness control.
