"""Diagnostic counters for the USDTIRT reference in the WebSocket store (no admission change)."""
from luna.mvp.ws_feed import REF_SYMBOL, WsBookStore

PREFIX = "public:orderbook-"
VALID = {"bids": [["1000000", "5"]], "asks": [["1000100", "5"]]}
ONE_SIDED = {"bids": [["1000000", "5"]], "asks": []}


def test_valid_reference_book_is_stored_and_not_counted():
    store = WsBookStore()
    assert store.apply(PREFIX + REF_SYMBOL, VALID, 1_000) is True
    assert store.ref_drops == {}
    assert store.ref_book_removed == 0


def test_one_sided_publication_is_counted_and_removes_stored_book():
    store = WsBookStore()
    store.apply(PREFIX + REF_SYMBOL, VALID, 1_000)
    assert store.apply(PREFIX + REF_SYMBOL, ONE_SIDED, 2_000) is False
    assert store.ref_drops == {"one_sided": 1}
    assert store.ref_book_removed == 1
    assert REF_SYMBOL not in store.fresh(2_000, 10_000)


def test_invalid_levels_and_non_dict_are_classified():
    store = WsBookStore()
    store.apply(PREFIX + REF_SYMBOL, {"bids": [["x", "1"]], "asks": [["1", "1"]]}, 1_000)
    store.apply(PREFIX + REF_SYMBOL, "garbage", 1_001)
    assert store.ref_drops == {"invalid_levels": 1, "not_a_book": 1}
    assert store.ref_book_removed == 0  # nothing was stored, so nothing was removed


def test_other_symbols_are_not_counted():
    store = WsBookStore()
    store.apply(PREFIX + "BTCIRT", ONE_SIDED, 1_000)
    assert store.ref_drops == {}
    assert store.dropped == 1


def test_ref_publications_count_valid_and_invalid_only_for_reference():
    store = WsBookStore()
    store.apply(PREFIX + REF_SYMBOL, VALID, 1_000)
    store.apply(PREFIX + REF_SYMBOL, ONE_SIDED, 1_001)
    store.apply(PREFIX + "BTCIRT", VALID, 1_002)
    assert store.ref_publications == 2
