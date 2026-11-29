"""Summarise a funnel JSONL written by run_funnel.py (measurement only; no decisions).

Usage: PYTHONPATH=src python3 tools/funnel_log/summarize.py funnel/run.jsonl
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path


def summarise(path: Path) -> dict:
    header = inventory = None
    passes: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        kind = rec.get("type")
        if kind == "header":
            header = rec
        elif kind == "inventory":
            inventory = rec
        elif kind == "snapshot":
            agg = passes.setdefault(rec["evidence"], {
                "snapshots": 0, "cycles_considered": 0, "priced": 0, "selected": 0,
                "positive": 0, "rejected_by_code": Counter(), "max_net_profit": None,
                "max_net_return": None, "examples": [], "universe_entered_max": 0,
                "universe_verified_max": 0, "reference_missing": 0,
            })
            d = rec["discovery"]
            agg["snapshots"] += 1
            agg["cycles_considered"] += d["cycles_considered"]
            agg["priced"] += d["priced"]
            agg["selected"] += d["selected"]
            agg["positive"] += rec["profit_screen"]["positive"]
            agg["rejected_by_code"].update(d["rejected_by_code"])
            agg["universe_entered_max"] = max(agg["universe_entered_max"], rec["universe"]["entered_discovery"])
            agg["universe_verified_max"] = max(agg["universe_verified_max"], rec["universe"]["with_verified_rules"])
            if not rec["feed"]["reference_present"]:
                agg["reference_missing"] += 1
            mx = rec["profit_screen"]["net_profit"]["max"]
            if mx is not None and (agg["max_net_profit"] is None or Decimal(mx) > Decimal(agg["max_net_profit"])):
                agg["max_net_profit"] = mx
            rx = rec["profit_screen"]["net_return"]["max"]
            if rx is not None and (agg["max_net_return"] is None or Decimal(rx) > Decimal(agg["max_net_return"])):
                agg["max_net_return"] = rx
            if len(agg["examples"]) < 5:
                agg["examples"].extend(rec["examples_rejected"][: 5 - len(agg["examples"])])
    for agg in passes.values():
        agg["rejected_by_code"] = dict(agg["rejected_by_code"].most_common())
    return {"header": header, "inventory": (
        None if inventory is None else {k: inventory[k] for k in ("ts_ms", "symbols_total", "symbols_by_quote")}),
        "passes": passes}


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    print(json.dumps(summarise(Path(sys.argv[1])), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
