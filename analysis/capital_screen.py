"""Screen routes at an operator capital on the last recorded snapshot.

Screening only: fee is an UNVERIFIED placeholder grid, constraints are placeholders,
and no latency is applied. Not a profit claim.
Usage: python analysis/capital_screen.py <recording.jsonl> <irt_rial> <fee>
"""
import sys
from decimal import Decimal as D
from pathlib import Path

from luna.data_quality import ContentChangeTracker, CrossRateMonitor, filter_for_discovery
from luna.discovery import DiscoveryConfig, discover
from luna.replay import HUBS, _markets_and_constraints, build_history, load_snapshots


def main(path: str, irt_rial: str, fee: str) -> None:
    snaps = load_snapshots(Path(path))
    tracker, monitor = ContentChangeTracker(), CrossRateMonitor()
    for snap in snaps:
        for book in snap.books.values():
            tracker.observe(book, snap.received_ms)
        monitor.observe(snap.books)
    last = snaps[-1]
    markets, constraints = _markets_and_constraints(last.books, D(fee))
    fm, fb, _ = filter_for_discovery(markets, dict(last.books), tracker, monitor, now_ms=last.received_ms,
                                     max_silence_ms=30_000, max_unchanged_ms=None, quarantine_threshold=D("0.05"))
    # USDT-origin amount with the same toman value: 10M toman / (USDTIRT mid in toman).
    ub = last.books["USDTIRT"]
    usdt_rial = (ub.bids[0].price + ub.asks[0].price) / 2
    usdt_amount = (D(irt_rial) / 10) / (usdt_rial / 10)  # toman/toman; equals rial/rial
    # The capital grid is shared by all origins, so each origin is screened with its own grid.
    runs = {"IRT": (D(irt_rial), "rial"), "USDT": (D(str(round(usdt_amount, 2))), "USDT")}
    for origin, (amount, unit) in runs.items():
        cfg = DiscoveryConfig(hubs=HUBS, origins=frozenset({origin}), capital_grid=(amount,))
        res = discover(fm, fb, {s: constraints[s] for s in fb}, cfg, now_ms=last.received_ms, max_book_age_ms=30_000)
        print(f"fee={fee} origin={origin} capital={amount} {unit}: cycles={res.cycles_considered} priced={len(res.priced)}")
        for r in sorted(res.priced, key=lambda r: -r.net_profit)[:5]:
            print(f"  {r.route_id[:72]:72} net={r.net_profit:.4f} {unit}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
