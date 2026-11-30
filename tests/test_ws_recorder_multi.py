import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "nobitex_ws_recorder"))
import recorder  # noqa: E402

# SYNTHETIC frames only.


def test_newline_separated_push_frame_is_a_publication():
    a = json.dumps({"push": {"channel": "public:trades-BTCIRT", "pub": {"data": {"price": "1"}}}})
    b = json.dumps({"push": {"channel": "public:market-stats-BTCIRT", "pub": {"data": {"isClosed": False}}}})
    assert recorder._classify(a + "\n" + b) == ("publication", True)


def test_frame_with_no_push_part_stays_unparsed():
    assert recorder._classify("garbage\nmore garbage") == ("unparsed", False)


def test_single_object_classification_is_unchanged():
    assert recorder._classify("{}") == ("ping_or_empty", True)
    assert recorder._classify(json.dumps({"connect": {}})) == ("connect_reply", True)
