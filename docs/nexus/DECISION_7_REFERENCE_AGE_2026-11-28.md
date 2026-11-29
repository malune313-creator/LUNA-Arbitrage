# DECISION-7 — Maximum reference-price age (owner, 2026-11-28)

Owner decision: the reference price used for the derived minimum (DECISION-5) must be at most **5 seconds old**.
Value: `max_reference_age_ms = 5000`. Code: `OWNER_MAX_REFERENCE_AGE_MS` in `src/luna/mvp/derived_min_quantity.py`.

## Status
- WIRED (owner approval 2026-11-29). The live hunt uses `max_book_age_ms = 5000`; the decision-time check uses `decision_freshness(received_ms, decision_ms, 5000)`. A book older than 5000 ms, or dated in the future, is rejected as STALE_AT_DECISION. Tests: `tests/test_mvp_service.py` (5001 ms rejected, 5000 ms not rejected for age).
- The feed still keeps WebSocket books for up to `ws_max_age_ms = 10000`. The hunt's 5 s check is stricter, so no book older than 5 s reaches a decision. Lowering the feed window is a separate decision.
- Activation still needs: (1) a written source for `min_quantity` or owner acceptance of DECISION-5, (2) the per-decision freshness check in the service (not built), (3) the operator's latency and WebSocket interval measurements to confirm 5 s is achievable.

## Notes
- The derived minimum changes little within a few seconds, so the window mainly bounds the derived value's accuracy. The order-book gate remains the primary freshness control.
