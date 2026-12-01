"""Replay the same synthetic market through independent paper services."""
from decimal import Decimal
from unittest.mock import Mock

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
    assert first[0][-1]["trades_total"] > 0
