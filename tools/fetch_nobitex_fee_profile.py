"""Fetch the authenticated Nobitex fee profile with GET only and save a sanitized snapshot."""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from luna.fee_profile import fetch_profile


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    token = os.environ.get("NOBITEX_READONLY_TOKEN")
    if not token:
        parser.error("NOBITEX_READONLY_TOKEN environment variable is required")
    profile = fetch_profile(token, clock_ms=lambda: int(time.time() * 1000))
    document = {
        "schema_version": "1.0",
        "source": profile.source,
        "fetched_at_ms": profile.fetched_at_ms,
        "profile_id": profile.profile_id,
        "fee_raw": profile.fee_raw,
        "fee_usdt_raw": profile.fee_usdt_raw,
        "rate_unit": None,
        "fee_asset_semantics": "UNKNOWN",
        "note": "Set rate_unit only from verified documentation/evidence. Do not infer fee asset from these fields.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(document, indent=2), encoding="utf-8")
    print(f"fee profile snapshot saved: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
