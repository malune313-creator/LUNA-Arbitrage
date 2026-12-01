"""Replay the same synthetic market through independent paper services."""
import json
from decimal import Decimal
from io import BytesIO
from unittest.mock import Mock

import pytest

from luna.market_constraints import MarketConstraints
from luna.mvp.config import MvpConfig
from luna.mvp.service import LunaService


def test_replay_reproduces_decisions_and_ledger(tmp_path):
    payload = {
        "status": "ok",
        "BTCIRT": {"bids": [["6120000000", "1"]], "asks": [["6120100000", "1"]]},
        "BTCUSDT": {"bids": [["60000", "1"]], "asks": [["60001", "1"]]},
        "ETHIRT": {"bids": [["299900000", "10"]], "asks": [["300000000", "10"]]},
        "ETHUSDT": {"bids": [["3000", "10"]], "asks": [["3001", "10"]]},
        "USDTIRT": {"bids": [["100000", "10000"]], "asks": [["100100", "10000"]]},
    }
    rules = {
        symbol: MarketConstraints(
            Decimal("1") if symbol.endswith("IRT") else Decimal("0.01"),
            Decimal("0.000001"), Decimal("0.000001"), Decimal("0"),
        )
        for symbol in payload if symbol != "status"
    }
    records = [
        {"received_ms": 1_000_000 + i * 1_000, "payload": payload}
        for i in range(5)
    ]

    results = []
    for name in ("first", "second"):
        cfg = MvpConfig(state_dir=tmp_path / name)
        opener = Mock(side_effect=AssertionError("replay attempted a network request"))
        service = LunaService(cfg, rules=rules, opener=opener)
        try:
            snapshots = list(service.replay(records))
            results.append((snapshots, cfg.ledger_path.read_bytes()))
        finally:
            service.close()
        opener.assert_not_called()

    first, second = results
    assert first == second
    assert first[0][-1]["trades_total"] == 1
    dedupe = json.loads(first[1])["dedupe"]
    assert dedupe["consumed"]
    for field in ("last_seen", "consumed", "cooldown", "level_used"):
        assert list(dedupe[field]) == sorted(dedupe[field])
    for levels in dedupe["level_used"].values():
        assert levels == sorted(levels, key=lambda level: (level[0], level[1]))

    cfg = MvpConfig(state_dir=tmp_path / "rest")
    clock_ms = 0

    def open_snapshot(request, *, timeout):
        response = BytesIO(json.dumps(payload).encode("utf-8"))
        response.status = 200
        return response

    opener = Mock(side_effect=open_snapshot)
    service = LunaService(cfg, rules=rules, opener=opener, clock_ms=lambda: clock_ms)
    try:
        polled = []
        for record in records:
            clock_ms = record["received_ms"]
            polled.append(service.poll())
        assert cfg.ledger_path.read_bytes() == first[1]
    finally:
        service.close()

    assert opener.call_count == len(records)
    fields = ("generated_ms", "last_snapshot", "balances", "realized", "trades_total")
    assert [[doc[key] for key in fields] for doc in polled] == [
        [doc[key] for key in fields] for doc in first[0]
    ]


def test_replay_rejects_regressing_receive_time_before_processing(tmp_path):
    cfg = MvpConfig(state_dir=tmp_path)
    service = LunaService(cfg, clock_ms=lambda: 42)
    payload = {"status": "ok"}
    records = [
        {"received_ms": timestamp, "payload": payload}
        for timestamp in (1_000, 1_000, 999)
    ]
    try:
        replay = service.replay(records)
        assert [next(replay)["generated_ms"] for _ in range(2)] == [1_000, 1_000]
        with pytest.raises(ValueError, match=r"record 3.*999.*1000"):
            next(replay)
        assert service.state.snapshots_admitted == 2
        assert service._clock_ms() == 42
    finally:
        service.close()
