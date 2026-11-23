import json
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "nobitex_market_rules"))
import observe  # noqa: E402

# SYNTHETIC recorder lines, shaped like tools/nobitex_ws_recorder/recorder.py output. Not live data.


def _line(channel, data, seq):
    raw = json.dumps({"push": {"channel": channel, "pub": {"data": data}}})
    return json.dumps({"session_id": "t", "seq": seq, "received_ms": seq, "event": "publication",
                       "parsed": True, "raw": raw}, ensure_ascii=False)


def _write(path, lines):
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_trade_grid_gcd_and_gap(tmp_path):
    lines = [
        _line("public:trades-BTCIRT", {"price": "170600000000", "time": 1, "type": "buy", "volume": "0.000003"}, 1),
        _line("public:trades-BTCIRT", {"price": "170600000010", "time": 2, "type": "sell", "volume": "0.000010"}, 2),
        _line("public:trades-BTCIRT", {"price": "170600000040", "time": 3, "type": "sell", "volume": "0.000001"}, 3),
    ]
    trades, _ = observe.analyse([_write(tmp_path / "a.jsonl", lines)])
    t = trades["BTCIRT"]
    prices = sorted(t["prices"])
    assert observe.gcd_dec(prices) == Fraction(10)
    gaps = [b - a for a, b in zip(prices, prices[1:]) if b > a]
    assert min(gaps) == Decimal("10")
    assert observe.gcd_dec(t["volumes"]) == Fraction(1, 10**6)


def test_bad_trade_frames_are_counted_not_used(tmp_path):
    lines = [_line("public:trades-BTCUSDT", {"price": "not-a-number", "volume": "1"}, 1),
             _line("public:trades-BTCUSDT", {"price": "63194.59", "volume": "0.5"}, 2)]
    trades, _ = observe.analyse([_write(tmp_path / "b.jsonl", lines)])
    assert trades["BTCUSDT"]["bad"] == 1
    assert trades["BTCUSDT"]["prices"] == {Decimal("63194.59")}


def test_market_stats_isclosed_values(tmp_path):
    lines = [_line("public:market-stats-BTCIRT", {"isClosed": False, "latest": "1"}, 1),
             _line("public:market-stats-BTCIRT", {"isClosed": True}, 2),
             _line("public:market-stats-all", {"isClosed": False}, 3)]
    _, stats = observe.analyse([_write(tmp_path / "c.jsonl", lines)])
    assert stats["BTCIRT"]["isClosed"] == {False, True}
    assert "all" not in stats


def test_unparsed_and_non_publication_events_are_ignored(tmp_path):
    lines = [json.dumps({"seq": 1, "event": "connected", "received_ms": 1}),
             json.dumps({"seq": 2, "event": "publication", "parsed": False, "raw": "garbage", "received_ms": 2})]
    trades, stats = observe.analyse([_write(tmp_path / "d.jsonl", lines)])
    assert trades == {} and stats == {}


def test_report_states_observed_only(tmp_path):
    lines = [_line("public:trades-ETHIRT", {"price": "1", "volume": "1"}, 1)]
    trades, stats = observe.analyse([_write(tmp_path / "e.jsonl", lines)])
    assert observe.report(trades, stats).startswith("OBSERVED ONLY")
