from decimal import Decimal as D
import json

import pytest

from luna.fee_profile import FeeProfileSnapshot, FeeRateUnit, fetch_profile


def payload():
    return {"status": "ok", "profile": {"id": 42, "fee": "0.35", "feeUsdt": "0.20"}}


def test_profile_preserves_raw_values_and_requires_explicit_unit():
    profile = FeeProfileSnapshot.from_payload(payload(), fetched_at_ms=1700000000000,
                                               source="NOBITEX_GET_USERS_PROFILE")
    assert profile.fee_raw == "0.35"
    assert profile.fee_usdt_raw == "0.20"
    assert profile.rate_for_quote("IRT", FeeRateUnit.PERCENT) == D("0.0035")
    assert profile.rate_for_quote("USDT", FeeRateUnit.PERCENT) == D("0.0020")
    assert profile.rate_for_quote("IRT", FeeRateUnit.FRACTION) == D("0.35")


def test_profile_does_not_guess_unsupported_quote_or_rate_unit():
    profile = FeeProfileSnapshot.from_payload(payload(), fetched_at_ms=1700000000000,
                                               source="test")
    with pytest.raises(ValueError, match="no Nobitex profile fee field"):
        profile.rate_for_quote("BTC", FeeRateUnit.PERCENT)
    with pytest.raises(ValueError, match="normalized fee rate"):
        profile.rate_for_quote("IRT", FeeRateUnit.FRACTION)


def test_profile_rejects_missing_fields_and_bad_status():
    with pytest.raises(ValueError, match="missing fee"):
        FeeProfileSnapshot.from_payload({"status": "ok", "profile": {"fee": "0.2"}},
                                         fetched_at_ms=1700000000000, source="test")
    with pytest.raises(ValueError, match="status"):
        FeeProfileSnapshot.from_payload({"status": "error", "profile": {}},
                                         fetched_at_ms=1700000000000, source="test")


def test_read_only_fetch_uses_auth_header_and_get_without_leaking_token():
    class Response:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps(payload()).encode()

    seen = {}
    def opener(request, timeout):
        seen["method"] = request.get_method()
        seen["auth"] = request.get_header("Authorization")
        seen["url"] = request.full_url
        return Response()

    profile = fetch_profile("secret-token", opener=opener, clock_ms=lambda: 1700000000000)
    assert seen["method"] == "GET"
    assert seen["auth"] == "Token secret-token"
    assert seen["url"].endswith("/users/profile")
    assert profile.source == "NOBITEX_GET_USERS_PROFILE"
