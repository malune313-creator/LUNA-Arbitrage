"""Funnel log: measurement only. Checks counts add up and labels are kept; no decision is tested here."""
import importlib.util
import json
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from luna.discovery import DiscoveryConfig, discover
from luna.funnel_log import (
    EVIDENCE_EXECUTABLE,
    EVIDENCE_SCREEN_ONLY,
    FunnelInput,
    append_jsonl,
    funnel_record,
)

_PATH = Path(__file__).resolve().parents[1] / "tools" / "paper_simulation" / "run_simulation.py"
_spec = importlib.util.spec_from_file_location("run_simulation", _PATH)
sim = importlib.util.module_from_spec(_spec)
sys.modules["run_simulation"] = sim
_spec.loader.exec_module(sim)

START_MS = 1_800_000_000_000


def _one_snapshot(seed: int = 7):
    snaps = list(sim.build_snapshots(20, seed, START_MS, 5_000, 0.85, 1.0))
    return snaps[-1]


def _run(books, markets_symbols):
    from luna.cycle_pricing import MarketSpec
    markets = {}
    for s in markets_symbols:
        base, quote = (s[:-4], "USDT") if s.endswith("USDT") else (s[:-3], "IRT")
        markets[s] = MarketSpec(s, base, quote, D("0.0013") if quote == "USDT" else D("0.0025"))
    constraints = {s: sim.SYNTHETIC_RULES[s] for s in markets_symbols}
    ts, _ = None, None
    result = discover(markets, books, constraints, DiscoveryConfig(),
                      now_ms=START_MS + 20 * 5_000, max_book_age_ms=5_000)
    return markets, result


def test_counts_add_up_to_cycles_considered():
    ts, books = _one_snapshot()
    _, result = _run(books, list(sim.SYNTHETIC_RULES))
    rec = funnel_record(
        FunnelInput(ts_ms=ts, evidence=EVIDENCE_SCREEN_ONLY, feed_books=books,
                    universe_symbols=frozenset(sim.SYNTHETIC_RULES), verified_symbols=frozenset()),
        result,
    )
    d = rec["discovery"]
    assert d["rejected_total"] == sum(d["rejected_by_code"].values())
    assert d["rejected_total"] == sum(sum(v.values()) for v in d["rejected_by_origin"].values())
    assert d["priced"] + d["rejected_total"] == d["cycles_considered"]
    assert rec["profit_screen"]["positive"] <= d["priced"]


def test_evidence_label_is_kept_and_unknown_label_is_refused():
    ts, books = _one_snapshot()
    _, result = _run(books, list(sim.SYNTHETIC_RULES))
    inp = FunnelInput(ts_ms=ts, evidence=EVIDENCE_EXECUTABLE, feed_books=books,
                      universe_symbols=frozenset(sim.SYNTHETIC_RULES), verified_symbols=frozenset(sim.SYNTHETIC_RULES))
    assert funnel_record(inp, result)["evidence"] == EVIDENCE_EXECUTABLE
    with pytest.raises(ValueError):
        funnel_record(FunnelInput(ts, "PROFIT", books, frozenset(), frozenset()), result)


def test_feed_section_reports_reference_and_ages():
    ts, books = _one_snapshot()
    _, result = _run(books, list(sim.SYNTHETIC_RULES))
    rec = funnel_record(
        FunnelInput(ts_ms=ts, evidence=EVIDENCE_SCREEN_ONLY, feed_books=books,
                    universe_symbols=frozenset(sim.SYNTHETIC_RULES), verified_symbols=frozenset()),
        result,
    )
    feed = rec["feed"]
    assert feed["books_total"] == len(books)
    assert feed["reference_present"] is True
    assert feed["reference_age_ms"] == max(0, ts - books["USDTIRT"].received_timestamp_ms)
    assert sum(feed["book_age_buckets"].values()) == len(books)


def test_empty_verified_universe_is_visible_not_hidden():
    ts, books = _one_snapshot()
    _, result = _run(books, list(sim.SYNTHETIC_RULES))
    rec = funnel_record(
        FunnelInput(ts_ms=ts, evidence=EVIDENCE_EXECUTABLE, feed_books=books,
                    universe_symbols=frozenset(), verified_symbols=frozenset()),
        result,
    )
    assert rec["universe"]["with_verified_rules"] == 0
    assert rec["universe"]["entered_discovery"] == 0


def test_append_jsonl_writes_one_line_per_record(tmp_path: Path):
    path = tmp_path / "funnel.jsonl"
    append_jsonl(path, {"a": 1})
    append_jsonl(path, {"b": "x"})
    lines = path.read_text(encoding="utf-8").splitlines()
    assert [json.loads(x) for x in lines] == [{"a": 1}, {"b": "x"}]
