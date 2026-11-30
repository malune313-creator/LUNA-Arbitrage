# Increment 1.7 — Runtime Orchestration

## Goal

Provide a safe, explicit lifecycle supervisor around the existing public Nobitex metadata adapters and Increment 1.6 order-book collector. This increment remains read-only and paper-only.

## Scope

- Explicit immutable runtime configuration.
- Explicit market-symbol allowlist; never subscribe to every catalogue market by default.
- Public market statistics and system-options refresh at startup and on explicit request.
- Fail-closed validation when a configured market is closed, missing, or cannot be resolved.
- Build a catalogue snapshot with only an explicitly configured fee tier; never infer an account tier.
- Start and supervise the historical market-data collector.
- Expose lifecycle state, catalogue counts, collector counters, inter-market skew, task liveness, and last error.
- Graceful stop, cancellation, and closure of runtime-owned HTTP clients.
- Dependency injection for deterministic tests.

## Lifecycle

`CREATED → STARTING → RUNNING → STOPPING → STOPPED`

Any startup or collector failure transitions the runtime to `FAILED`. A collector stream that ends normally is also treated as unexpected in a long-running runtime. A failed runtime must not silently resume or claim healthy operation.

## Safety constraints

- No private-account endpoints, credentials, order placement, cancellation, amendment, or withdrawal methods.
- No strategy execution or live-trading switch is introduced.
- Symbols must be explicitly configured and must exist as enabled markets in the current public catalogue.
- Unknown fee tier remains unknown; the runtime does not enable execution readiness by guessing.
- Market-data freshness remains enforced by the existing WebSocket adapter; archive timestamps remain Decimal-safe strings.

## Validation

- Runtime configuration rejects empty/invalid/duplicate symbols and invalid timing values.
- Startup fails closed for closed or unresolved configured markets.
- Health reports catalogue counts and collector counters.
- Graceful stop cancels collector tasks and closes only clients owned by the runtime.
- Unexpected feed termination/failure is surfaced as `FAILED`.
- Full offline suite: 155 passed; compile check passed.

## Limitations / next work

- Catalogue refresh is startup/manual, not periodic scheduling.
- No end-to-end scan → profitability → risk → paper-execution pipeline is wired into the runtime.
- No production REST/WebSocket qualification or soak test has been run.
- No dashboard/API, alerting, retention/rotation, or empirical profitability evidence is included.
