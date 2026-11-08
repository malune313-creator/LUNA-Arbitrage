# Paper Settlement and Realized P&L Classification

P&L is denominated in the configured accounting asset (IRR). The classifier
returns REALIZED only when the settlement includes an accounting-asset delta
and every other asset's net delta is exactly zero. Otherwise it returns HOLD
and lists residual assets. It never values BTC/ETH/etc. using guessed prices.

A REALIZED result's value is the net accounting-asset delta supplied by the
settlement layer. The caller must ensure that deltas represent the complete
cycle's net balance movement, including input capital, output proceeds and
all supported fees. The classifier itself does not verify fills, exchange fee
semantics, market prices, or ledger settlement. Residual inventory requires
separate valuation and reconciliation before economic P&L can be reported.
