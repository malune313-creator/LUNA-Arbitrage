import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "nobitex_market_rules"))
import observe  # noqa: E402

# SYNTHETIC. One WebSocket frame carrying two newline-separated push messages, which the
# recorder stores as 'unparsed' because a plain json.loads fails on it.


def test_multi_message_frame_is_split_and_both_messages_are_used(tmp_path):
    trade = {"push": {"channel": "public:trades-BTCIRT",
                      "pub": {"data": {"price": "170600000010", "volume": "0.000002"}}}}
    stats = {"push": {"channel": "public:market-stats-BTCIRT", "pub": {"data": {"isClosed": False}}}}
    raw = json.dumps(trade) + "\n" + json.dumps(stats)
    path = tmp_path / "multi.jsonl"
    path.write_text(json.dumps({"event": "unparsed", "parsed": False, "raw": raw, "seq": 1}) + "\n",
                    encoding="utf-8")
    trades, stats_out = observe.analyse([path])
    assert trades["BTCIRT"]["prices"] == {observe.Decimal("170600000010")}
    assert stats_out["BTCIRT"]["isClosed"] == {False}


def test_non_json_garbage_in_a_frame_is_skipped(tmp_path):
    path = tmp_path / "garbage.jsonl"
    path.write_text(json.dumps({"event": "unparsed", "raw": "\u000b� no pong"}) + "\n", encoding="utf-8")
    trades, stats = observe.analyse([path])
    assert trades == {} and stats == {}
