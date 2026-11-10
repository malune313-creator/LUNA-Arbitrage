# Connection Supervisor Contract

## Purpose
The shared supervisor coordinates lifecycle and retry policy for independent public
market-data feeds. It does not own sockets, parse venue payloads, or assert that a
reconnect has succeeded. Venue adapters remain responsible for transport operations.

## Feed identity and isolation
A feed is keyed by normalized `(venue, symbol)`. Each feed owns its lifecycle,
connection epoch, retry counter, and trusted-publication gate. A failure reported
for one key must not mutate another feed.

## Retry behavior
- Exponential backoff: base delay multiplied by powers of two.
- Delay is capped by `max_delay_seconds`.
- Bounded symmetric jitter is injected through a deterministic random provider.
- `max_attempts` counts scheduled recovery attempts; the next failure blocks the feed.
- A successful transition to LIVE_TRUSTED resets the retry counter.
- The supervisor returns a RecoveryPlan; the caller must wait for the delay and
  execute reconnect/resubscribe/resnapshot. No socket operation occurs in this module.

## Trust and recovery
A feed remains untrusted after reconnect. The adapter must complete transport
connection, subscription, fresh snapshot acquisition, venue-specific validation,
and snapshot/stream reconciliation before calling `mark_trusted(..., True)`.
A false or missing reconciliation result cannot open the trusted gate.

## Incident and health surfaces
Each reported failure produces an immutable FeedIncident with venue, symbol,
connection epoch, attempt, reason, resulting state, and exhaustion flag.
`health_snapshot()` returns a stable read-only snapshot suitable for metrics or
health endpoints. It is not a durable incident archive; persistence is a separate
integration task.

## Current limitations
- No async task runner, socket manager, heartbeat monitor, or timer is included.
- Retry plans are returned to the caller; they are not autonomously executed.
- Incident records are in-memory only.
- Venue-specific reconnect, resubscribe, snapshot retrieval and reconciliation
  remain adapter responsibilities.
- Ramzinex remains blocked pending authoritative API/schema evidence.

## Acceptance tests
The unit tests cover venue isolation, exponential backoff, retry exhaustion,
retry reset after trust is restored, input validation, and read-only health/incident
snapshots. Live network recovery and cross-process coordination are not covered.
