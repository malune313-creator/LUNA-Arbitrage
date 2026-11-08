# Persistent Paper Portfolio and Atomic Reservations

PaperPortfolio uses SQLite transactions with BEGIN IMMEDIATE to serialize reservation writes. Monetary values are stored as decimal strings and parsed with Decimal; binary floating point is not used. A reservation ID is idempotent only when its asset, amount and ACTIVE state match exactly. Reuse with a different payload or closed reservation is rejected.

Balances are manually seeded paper balances, not exchange balances. Reservations reduce available balance but do not debit the ledger; release restores availability. This first slice does not yet settle fills, book realized P&L, handle multi-asset atomic cycle reservations, or recover partially completed routes. Do not use it as a live portfolio.
