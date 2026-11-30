"""Hunt session: feed gate -> hunter -> recorder, per snapshot, fail closed."""
import json
from decimal import Decimal as D

import pytest

from luna.data_quality import MarketFeedGate
from luna.hunt_session import OpportunityRecorder, run_hunt_session, run_paper_hunt
from test_route_sizing import _triangle_books
from test_discovery import constraints, markets

CAP = {"IRT": D("10000"), "USDT": D("36.82")}
MIN = {"IRT": D("1"), "USDT": D("0.001")}


def test_hunt_requires_a_feed_gate():
    with pytest.raises(ValueError, match="MarketFeedGate"):
        run_paper_hunt(markets(), _triangle_books(D("3")), constraints(), None, now_ms=10, capital=CAP, min_entry=MIN)


def test_single_snapshot_admits_no_opportunity_during_warm_up():
    gate = MarketFeedGate()
    books = _triangle_books(D("3"))
    gate.observe(books, 10)
    report = run_paper_hunt(markets(), books, constraints(), gate, now_ms=10, capital=CAP, min_entry=MIN)
    assert report.routes == ()
    assert report.gate_rejections


def test_warm_up_then_hunt_returns_routes_and_records_them(tmp_path):
    gate = MarketFeedGate(quarantine_threshold=D("0.5"))
    books = _triangle_books(D("3"))
    for t in (8, 9, 10):
        gate.observe(books, t)
    out = tmp_path / "opps.jsonl"
    recorder = OpportunityRecorder(out)
    # The fixture's BTC cross-rate is ~7% off (the guard correctly blocks it at 5%), and its BNB
    # cycle has no BNB/USDT pair (fail closed); disable both guards here to test the session wiring.
    report = run_paper_hunt(markets(), books, constraints(), gate, now_ms=10, capital=CAP, min_entry=MIN,
                            recorder=recorder, max_cross_deviation=None, max_spread=None,
                            min_legs=3)  # wiring test on a triangle fixture
    assert report.routes
    line = json.loads(out.read_text().splitlines()[0])
    assert line["ts"] == 10 and len(line["routes"]) == len(report.routes)
    assert all(D(r["best_amount"]) >= MIN[r["origin"]] for r in line["routes"])


def test_replay_writes_one_record_per_snapshot(tmp_path):
    gate = MarketFeedGate(quarantine_threshold=D("0.5"))
    snapshots = [(t, _triangle_books(D("3"))) for t in (8, 9, 10, 11)]
    out = tmp_path / "replay.jsonl"
    summary = run_hunt_session(snapshots, markets(), constraints(), gate, capital=CAP, min_entry=MIN,
                               out_path=out, max_cross_deviation=None)
    lines = out.read_text().splitlines()
    assert len(lines) == 4
    assert summary["snapshots"] == 4
