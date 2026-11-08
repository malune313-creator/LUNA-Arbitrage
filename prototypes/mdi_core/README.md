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
- Typed adapter protocol and provenance-carrying data envelope.
- Freshness assessment based on monotonic receive time.

## Run tests

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
```

A GitHub Actions workflow is defined at .github/workflows/mdi-core-tests.yml. Latest verified run: 22 unit tests passed on Python 3.12 (run 42487497293). This is offline CI only, not live exchange integration testing.

## Deliberate boundaries

- No network client, exchange-specific adapter, credentials, order placement, persistence, production event bus, or live strategy connection.
- A recovery probe only changes path eligibility. An adapter must establish a valid session and validate the capability-specific data contract before reporting success.
- Freshness is measured from local monotonic receive time. Source event timestamps are retained as provenance and require a separate venue-specific clock-skew policy.
- A REST snapshot is not treated as a substitute for a continuous WebSocket delta stream. Order-book consumers must invalidate and resynchronize from a fresh snapshot plus venue-defined sequence rules after continuity loss.
- Cooldown time is supplied by the caller using a monotonic clock. The controller does not sleep, schedule tasks, or bypass venue rate limits.
- Retry-After must be parsed by the transport adapter and passed as a non-negative duration. Never retry before that deadline.
- This remains a prototype, not production-ready software. Live exchange use and connection to a trading strategy are out of scope.

## Remaining engineering work

1. Implement and verify each venue-specific sequence rule from its official protocol documentation; the current guard only enforces an injected rule.
2. Add capability-specific freshness thresholds and a watchdog.
3. Add bounded queues, backpressure, metrics, structured logs, and durable raw evidence.
4. Add async transport supervision, cancellation and shutdown semantics.
5. Integrate only after the actual LUNA source package is synchronized and reviewed.
6. Add property, concurrency, restart-recovery and common-mode failure tests.
