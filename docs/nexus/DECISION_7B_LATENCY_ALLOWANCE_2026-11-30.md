# DECISION-7B — Latency allowance (owner, 2026-11-30)

Owner statement (chat, 2026-11-30): "حداکثر ۸ ثانیه تاخیر اجازه می‌دهم" (a maximum of 8 seconds of delay is allowed).

## Status
- RECORDED. Not wired. The code still uses the 5 s limit from DECISION-7 (`OWNER_MAX_REFERENCE_AGE_MS = 5000`, `max_book_age_ms = 5000`).
- Scope is ambiguous and must be confirmed by the owner before code changes:
  (a) maximum age of an order-book snapshot at decision time (replaces the 5 s book-age gate);
  (b) maximum end-to-end delay from exchange timestamp to decision (ingest + processing);
  (c) maximum age of the reference price (DECISION-5 derived minimum only).

## Evidence needed before wiring
- Operator-network latency (not yet measured; GitHub runner only: median 747 ms, p95 1185 ms, max 3015 ms).
- Nobitex documentation: cached responses under 1 s; WebSocket publishes on change only (so a quiet market can legitimately look older than 8 s).

## Limits
- An 8 s allowance does not make a book fresh. A quiet market can be old and still correct, and a fast market can be stale at 1 s. The gate must check the exchange timestamp, not only the local receive time.
- No profit claim follows from this decision.
