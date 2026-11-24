import json
from pathlib import Path

from luna.mvp.rules import load_verified_rules

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "artifacts" / "nobitex" / "market_rules_candidate_2026-11-24.json"


def test_candidate_file_yields_no_executable_market():
    assert load_verified_rules(CANDIDATE) == {}


def test_candidate_never_marks_tick_step_or_min_quantity_as_verified():
    doc = json.loads(CANDIDATE.read_text(encoding="utf-8"))
    for item in doc["markets"]:
        for name in ("tick_size", "step_size", "min_quantity"):
            assert item[name] is None, (item["symbol"], name)
            assert item["verification"][name] not in ("VERIFIED", "OPERATOR_CONFIRMED"), (item["symbol"], name)
