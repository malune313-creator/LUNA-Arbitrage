# Persistent Paper Portfolio and Atomic Reservations

PaperPortfolio uses SQLite transactions with BEGIN IMMEDIATE. Monetary values
are stored as decimal strings and parsed with Decimal; binary floating point is
not used. Balances are manually seeded paper balances, never exchange balances.

## Single-asset reservations
A reservation ID is idempotent only when its asset, amount and ACTIVE state
match exactly. Reuse with a different payload or closed reservation is rejected.

## Multi-asset atomic reservations
reserve_many(batch_id, amounts) validates all assets and available balances
inside one write transaction before inserting any rows. If any asset is missing
or insufficient, the whole batch rolls back. Identical active batches are
idempotent; changed payloads and reuse after release are rejected.
release_many releases every asset reservation in the batch atomically.
Single and batch reservations share the same available-balance calculation,
preventing double allocation across the two APIs.

## Scope and limitations
- This is a paper-only reservation ledger, not an exchange balance connector.
- Reserving does not debit balances or settle fills.
- No fill settlement, realized/unrealized P&L, fees, residual asset reconciliation,
  multi-process opportunity lease or cycle recovery state machine is provided.
- Batch reservations are atomic within this SQLite database transaction.
- No live orders, credentials or withdrawals are supported.

Tests cover rollback across assets, idempotency, conflict handling, release,
persistence, and shared balance limits.

## Risk-gated atomic admission
reserve_many_with_risk(batch_id, amounts, policy) evaluates explicit risk caps
and inserts the reservation rows under the same SQLite BEGIN IMMEDIATE write
transaction. It derives current reserved exposure and active batch count from
the ledger itself, avoiding a separate stale pre-check. Explicit limit breaches
raise RiskAdmissionRejected; missing policy coverage raises RiskAdmissionHold;
insufficient seeded paper balance raises InsufficientAvailableBalance. All
failure paths roll back without reserving any asset.

This gate is only as complete as its configured policy: exposure is measured
per asset in native units, not converted into IRR. A future valuation layer is
required before a portfolio-wide cross-asset notional cap can be interpreted
as a common-currency economic risk limit.

## Atomic paper settlement
settle_many(batch_id, settlement_id, deltas) applies signed Decimal balance
deltas and closes the active reservation batch in one SQLite write transaction.
Negative values debit an asset; positive values credit it. The method rejects
unknown balances, duplicate settlement IDs with changed payloads, second
settlement of the same batch, and any debit that would impair another active
reservation. Identical settlement retries are idempotent. Failed settlements
leave both balances and reservations unchanged.

This records paper balance movements only. It does not prove that a real
exchange fill occurred, compute a common-numeraire valuation for residual
inventory, or calculate realized P&L when non-accounting assets remain.
