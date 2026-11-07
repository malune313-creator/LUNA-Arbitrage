# LUNA V2 — Cycle Pricing Contract (Initial Paper Baseline)

## Scope
The first pricing implementation starts and ends in Iranian rial (IRR). It evaluates a fixed candidate amount sequentially across each directed market edge, using the full visible order-book depth and a versioned fee rate.

## Supported fee semantics
This baseline supports only a proportional fee deducted from the received output asset:
- gross output is produced by the depth-aware conversion function;
- fee = gross output × fee rate;
- net output = gross output − fee.

Any fee charged in the input asset, a third asset, with a minimum, discount, or non-proportional rounding is not silently approximated. Such semantics require a dedicated implementation and verified configuration before activation.

## Admission behavior
- Missing market metadata/book, invalid book state, symbol mismatch, invalid edge direction, or insufficient depth raises a deterministic rejection.
- Every leg consumes the prior leg's net output.
- The final asset must equal IRR.
- Net profit (IRR) = final IRR − initial IRR.
- ROI = net profit / initial IRR.
- Per-leg input, gross output, fee, net output and levels consumed are retained.

## Explicit limitations
This is not yet a complete exchange-faithful execution simulator. It does not yet model market tick/step quantization, minimum notional, fee tier selection, third-asset fee balances, book synchronization/skew, latency, partial fills, or portfolio reservations. Those conditions must block any live-trading interpretation. It is paper-only.
