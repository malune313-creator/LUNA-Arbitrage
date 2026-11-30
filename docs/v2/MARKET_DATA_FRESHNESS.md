# Market Data Freshness & Synchronization Gate

## Purpose
Reject stale, future-dated, invalid-status, or mutually unsynchronized order books before multi-leg pricing. This is a deterministic admission gate, not a feed synchronizer.

## Contract
- The caller supplies all books required by a candidate cycle and an injected now_ms.
- max_received_age_ms, max_exchange_age_ms, and max_cross_book_skew_ms are mandatory explicit policy values. No Nobitex-specific threshold is assumed.
- Received age is measured from local receipt timestamp; exchange age from exchange timestamp.
- Cross-book skew is max(exchange timestamp) minus min(exchange timestamp).
- Future timestamps, stale books, non-VALID status, empty book sets, and excessive skew reject the set with stable reason codes.
- Results are deterministic for identical inputs. No wall clock, network, sleep, or mutable global state is used.

## Limitations
- Timestamp validity does not prove WebSocket sequence continuity or snapshot/delta synchronization.
- Clock drift between the local host and exchange can cause false rejection or acceptance; production deployment needs measured clock health.
- This gate is not yet wired into price_cycle; orchestration must call it before pricing.
- Thresholds require operator configuration and measured Nobitex feed behavior before production use.

## Exit evidence
Unit tests cover fresh synchronized books, stale receive time, stale exchange time, future timestamps, cross-book skew, empty inputs, and invalid policy values.
