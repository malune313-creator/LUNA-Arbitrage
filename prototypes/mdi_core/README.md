# LUNA MDI Core Prototype

This directory contains an isolated, deterministic control-plane prototype for LUNA Market Data Intelligence (MDI).

## Implemented

- One controller per exchange/capability pair; controller state is isolated.
- Strict capability filtering and ordered P1 -> P2 -> P3 sequential failover.
- Retry-After duration support for rate-limit cooldowns, with a configurable default when the venue supplies no duration.
- Caller-driven monotonic-time advancement; no hidden wall-clock reads or background timers.
- Explicit recovery probes for inactive P1/P2/P3 paths after cooldown expiry.
- Controlled P1 failback requiring both a successful probe streak and a stability interval.
- Policy-blocked and unsupported paths remain excluded from selection and probing.
- Standard-library-only implementation.

## Run tests

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
```

## Deliberate boundaries

- No network client, exchange-specific adapter, credentials, order placement, persistence, production event bus, or live strategy connection.
- A recovery probe only changes path eligibility. An adapter must establish a valid session and validate the capability-specific data contract before reporting success.
- A REST snapshot is not treated as a substitute for a continuous WebSocket delta stream. Order-book consumers must invalidate and resynchronize from a fresh snapshot plus venue-defined sequence rules after continuity loss.
- Cooldown time is supplied by the caller using a monotonic clock. The controller does not sleep, schedule tasks, or bypass venue rate limits.
- Retry-After must be parsed by the transport adapter and passed as a non-negative duration. Never retry before that deadline.
- This remains a prototype, not production-ready software. Live exchange use and connection to a trading strategy are out of scope.

## Remaining engineering work

1. Define typed adapter and data-envelope contracts, including provenance and timestamps.
2. Add capability-specific freshness/validity policies and a watchdog.
3. Define snapshot/stream synchronization and sequence-gap invalidation contracts.
4. Add bounded queues, backpressure, metrics, structured logs, and durable raw evidence.
5. Add async transport supervision, cancellation and shutdown semantics.
6. Integrate only after the actual LUNA source package is synchronized and reviewed.
7. Add property, concurrency, restart-recovery and common-mode failure tests.
