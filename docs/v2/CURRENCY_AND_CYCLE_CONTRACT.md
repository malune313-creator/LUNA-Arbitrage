# LUNA V2 — Currency and Cycle Discovery Contract

## Reporting currency

- The portfolio's accounting and initial capital currency is Iranian rial (IRR).
- All final capital, net profit/loss, fees and ROI outputs must be expressed in IRR.
- Toman is display-only and equals 10 IRR; it must never be used as an internal accounting unit.
- Exchange payloads and market metadata must declare their price/amount units. The adapter must normalize values into explicit asset units before calculations.
- No assumption that a field named price or amount is IRR is permitted. Unknown unit metadata is a validation failure, not a guessed conversion.
- Fees paid in a non-IRR asset must be valued using an explicit executable conversion path and recorded separately. If no reliable valuation exists, net IRR profit is unavailable and the opportunity cannot pass the profitability gate.

## Cycle discovery

- Directed edges represent executable asset conversions, not merely symbol names.
- Closed cycles of 3, 4 or 5 legs are supported; 5 is a hard maximum.
- The discovery algorithm returns simple cycles only; repeated intermediate assets are rejected.
- Directionality is explicit. Reverse conversions are found only when reverse directed edges are supplied.
- Route identity is stable across starting-point rotations. Route identity is not an execution lock or a permanent blacklist.
- Every fresh market snapshot is re-evaluated. A recurring route receives a new opportunity instance when its market snapshot/version changes.
- Profitability is not inferred by graph discovery. Each edge must subsequently be priced from the appropriate bid/ask depth, fee schedule, precision, minimums and risk constraints.

## Re-entry and exposure

- A completed route may be evaluated again on a later fresh snapshot.
- Concurrent duplicate execution of the same opportunity instance is prohibited.
- A previously incomplete cycle with residual inventory must be reconciled before a new cycle is admitted.
- No permanent route-level blacklist is permitted.

## Validation status

The discovery module and unit tests are implemented in this commit. They require CI execution before being marked validated. The IRR accounting contract is specified; runtime normalization and fee conversion are not yet implemented.
