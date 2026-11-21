"""Replay the hunt session over a recording: gate -> hunter -> record, one line per snapshot.

Usage: PYTHONPATH=src python analysis/run_hunt_replay.py <recording.jsonl> <out.jsonl>
Paper only. Evidence of what the engine saw per snapshot; not a profit claim.
"""
import sys
from decimal import Decimal as D
from pathlib import Path

from luna.data_quality import MarketFeedGate
from luna.hunt_session import run_hunt_session
from luna.replay import _markets_and_constraints, load_snapshots

FEE = D("0.001")  # UNVERIFIED placeholder (S7)
from luna.paper_config import HUNT_CAPITAL as CAPITAL  # paper account: 100,000,000 rial and 100 USDT
from luna.paper_config import MIN_ENTRY  # 100,000 toman; USDT floor derived (UNVERIFIED)


def main(recording: str, out: str) -> None:
    snaps = load_snapshots(Path(recording))
    markets, constraints = _markets_and_constraints(snaps[-1].books, FEE)
    feed = [(s.received_ms, s.books) for s in snaps]
    gate = MarketFeedGate(quarantine_threshold=D("0.05"), consecutive=3)
    summary = run_hunt_session(feed, markets, constraints, gate, capital=CAPITAL, min_entry=MIN_ENTRY,
                               out_path=out, max_cross_deviation=D("0.05"))
    print(summary)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
