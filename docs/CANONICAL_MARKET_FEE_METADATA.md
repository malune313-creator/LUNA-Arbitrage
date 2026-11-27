# Canonical market metadata and fee profile contract

This contract implements NEXUS Domain Pack K.5.3, K.5.4, K.7, K.16.3 and K.16.4 for the Nobitex paper-only path.

## 1. Read-only fee profile

The module `luna.fee_profile.fetch_profile(token, ...)` provides a GET-only fetch function for `/users/profile`. Call it from a controlled local runner that obtains the read-only token from a secret manager or environment variable. The token must never be written to the output file or logs. Do not paste it into GitHub, Render logs, or chat. The helper is intentionally not wired into the Render service or a CLI that reads arbitrary environment variables.

The snapshot preserves the raw `fee` and `feeUsdt` values, source, profile ID and fetch timestamp. It deliberately leaves `rate_unit` unset and `fee_asset_semantics` as UNKNOWN. NEXUS says the sample values in profile documentation are not confirmed live account rates. The rate unit (fraction or percent) must be established from authoritative evidence; the code requires that choice explicitly.

## 2. Market metadata file

The live paper service now requires `LUNA_MARKET_METADATA_PATH` in addition to the verified market-rules file. The file must have this shape. Precision (decimal-place count) is retained separately from tick/step increments; neither may be substituted for the other:

```json
{
  "schema_version": "1.0",
  "markets": [
    {
      "exchange": "nobitex",
      "symbol": "BTCIRT",
      "market_type": "SPOT",
      "status": "ACTIVE",
      "base_asset": "BTC",
      "quote_asset": "IRT",
      "quote_unit": "RLS",
      "price_precision": "REPLACE_WITH_EXCHANGE_DECIMAL_PLACES",
      "amount_precision": "REPLACE_WITH_EXCHANGE_DECIMAL_PLACES",
      "price_tick": "REPLACE_WITH_VERIFIED_VALUE",
      "quantity_step": "REPLACE_WITH_VERIFIED_VALUE",
      "min_quantity": "REPLACE_WITH_VERIFIED_VALUE",
      "min_notional": "REPLACE_WITH_VERIFIED_VALUE",
      "fee_rate": "REPLACE_WITH_NORMALIZED_FRACTION",
      "fee_asset": "OUTPUT",
      "fee_source": "profile snapshot ID + fee-asset verification evidence",
      "fee_observed_ms": 0,
      "fee_profile_id": "REPLACE_WITH_PROFILE_ID",
      "source": "official market metadata and operator verification"
    }
  ]
}
```

This is a schema example, not an executable file. Replace every placeholder with verified evidence. A row is excluded unless market type/status, all constraints, fee rate, fee asset, fee source and fee observation timestamp are present. Only `fee_asset=OUTPUT` is currently supported by the pricing engine; BASE/QUOTE/third-token fee modes remain blocked until separately modeled and tested. Never infer OUTPUT from the profile response.

The existing rules file and canonical metadata file must agree exactly on tick, step, minimum quantity and minimum notional. A mismatch blocks that market.

## 3. Canonical order-book normalization

The feed path now emits a versioned canonical envelope containing exchange, symbol, base/quote assets, quote denomination unit, Decimal levels, exchange and receive timestamps, source, snapshot ID, integrity and health. Nobitex's IRT symbol remains the internal quote asset identifier used by LUNA; `quote_unit=RLS` records the exchange's actual denomination without silently converting RLS/IRT or changing route accounting.

Only books with a matching ACTIVE canonical market are passed into the paper discovery path. The original venue payload is not rewritten; source provenance remains attached to the normalized book.

## 4. Runtime safety

- No hard-coded quote-based fee fallback is used by the live service.
- The old quote-based helper is disabled by default and retained only for explicit legacy tests.
- Missing or unknown fee semantics, market status, precision or provenance means no executable market.
- No write endpoints, order placement, cancel, transfer or withdrawal capability is introduced.
- Synthetic metadata is for tests only and must not be copied to the primary Render service.

## 5. Acceptance status

Code and CI coverage are not proof that the user's account fee profile or current market metadata has been verified. Live paper discovery remains blocked until the operator supplies a sanitized profile snapshot and verified per-market metadata, then the feed is exercised against real read-only responses.
