# DECISION-9: no time cooldown per market (owner, 2026-11-29)

Owner statement: the 300-second market cooldown is rejected. Paper trades are gated by freshness,
route discovery and book change, not by a time lock.

## Change
- `market_cooldown_seconds` default: 300 -> 0 (config.py). `LUNA_MARKET_COOLDOWN_SECONDS` default is 0.
  A positive value still re-enables the time cooldown if set explicitly.
- Dashboard note updated.

## What still gates a trade (unchanged)
1. Same route, same books as last applied: `UNCHANGED_BOOK` (no double count).
2. Books older than 5000 ms at decision time: `STALE_AT_DECISION` (DECISION-7).
3. A market already used by an applied route in this snapshot: `DEPTH_CONSUMED`; released when that book changes.
4. Planned daily loss limit and risk controls (kill switch, halts, per-cycle loss limit).

## Consequence (not a profit claim)
- The upper bound M / (k x T) from the earlier note no longer applies. Trade rate is now limited by
  snapshot cadence (1 s poll, at most 60 per minute), book changes and the gates above.
- Repeated paper trades on quickly changing books are expected. Their survival and net result must be
  measured on recordings before any profit claim.

## Tests
- `test_default_has_no_time_cooldown`, `test_same_market_is_reusable_on_a_changed_book_without_cooldown`,
  `test_unchanged_book_is_still_not_reapplied_without_cooldown` in `tests/test_mvp_service.py`.
- The explicit 300 s cooldown test still passes (the mechanism remains configurable).
