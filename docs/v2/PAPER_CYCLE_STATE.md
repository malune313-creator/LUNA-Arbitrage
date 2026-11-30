# Durable Paper Cycle State Machine

PaperCycleStore persists a paper-only lifecycle in SQLite. It submits no orders
and makes no claim that simulated fills occurred. Every transition is explicit,
versioned and recorded in an append-only event table.

## States and transitions
CREATED -> RESERVED -> RUNNING -> PARTIALLY_FILLED / FILLED.
PARTIALLY_FILLED may resume RUNNING, become FILLED, be CANCELLED or require
NEEDS_RECONCILIATION. FILLED may become COMPLETED after cycle checks.
RESERVED may be released before execution. NEEDS_RECONCILIATION may be marked
COMPLETED or RELEASED only after an external reconciliation decision.
REJECTED, CANCELLED, COMPLETED and RELEASED are terminal.

## Concurrency and recovery
BEGIN IMMEDIATE serializes changes; expected_version rejects stale writers.
event_id is idempotent only for an identical target/version/payload. Reuse with
a changed payload is rejected. Cycle identity binds cycle_id to opportunity_id
and route_id. Event history survives restart and is ordered by version.

## Data contract
Event details are string-to-string. Decimal quantities must be serialized by
callers as decimal strings. Floats and arbitrary objects are rejected.

## Limitations
This is a lifecycle journal, not yet a complete execution simulator. Per-leg
order/fill aggregation, fee settlement, residual inventory valuation,
reconciliation algorithms, realized/unrealized P&L and automatic reservation
release remain to be implemented. Live trading is out of scope.
