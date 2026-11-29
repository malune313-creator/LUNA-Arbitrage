"""Randomised sweep of the slippage/recurrence gate logic. TEST VALUES ONLY.

The random limits here are NOT owner-approved and are NOT used by any live or simulation path.
Seeded, so every run is reproducible. Checks invariants that must hold for any limit values.
Paper only.
"""
import importlib.util
import random
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "tools" / "paper_simulation" / "run_simulation.py"
_spec = importlib.util.spec_from_file_location("run_simulation_sweep", _PATH)
sim = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = sim
_spec.loader.exec_module(sim)

SEED = 20261129
CASES = 400


@dataclass
class _Route:
    route_id: str
    leg_fills: tuple = field(default_factory=tuple)  # no legs: only the repeat and cooldown rules apply


def _random_case(rng: random.Random):
    gate = sim.Gates(Decimal(str(rng.randint(0, 50))), rng.randint(1, 5), rng.randint(0, 300_000))
    route_ids = [f"R{i}" for i in range(rng.randint(1, 4))]
    for _ in range(rng.randint(0, 12)):
        rid = rng.choice(route_ids)
        gate.completions[rid] = gate.completions.get(rid, 0) + 1
        gate.last_ms[rid] = rng.randint(0, 1_000_000)
    now = rng.randint(0, 1_100_000)
    return gate, route_ids, now


def test_sweep_repeat_and_cooldown_invariants():
    rng = random.Random(SEED)
    for _ in range(CASES):
        gate, route_ids, now = _random_case(rng)
        for rid in route_ids:
            reason = gate.check(_Route(rid), {}, now)
            done = gate.completions.get(rid, 0)
            last = gate.last_ms.get(rid)
            if done >= gate.max_repeats:
                assert reason == "REPEAT_LIMIT"
            elif last is not None and now - last < gate.cooldown_ms:
                assert reason == "RECURRENCE_COOLDOWN"
            else:
                assert reason is None


def test_sweep_is_deterministic():
    first = []
    second = []
    for out in (first, second):
        rng = random.Random(SEED)
        for _ in range(CASES):
            gate, route_ids, now = _random_case(rng)
            out.append(tuple(gate.check(_Route(r), {}, now) for r in route_ids))
    assert first == second


def test_sweep_cooldown_is_monotonic():
    """A longer cooldown never allows a route that a shorter cooldown rejects."""
    rng = random.Random(SEED)
    for _ in range(CASES):
        gate, route_ids, now = _random_case(rng)
        longer = sim.Gates(gate.max_bps, gate.max_repeats, gate.cooldown_ms + rng.randint(0, 300_000))
        longer.completions = dict(gate.completions)
        longer.last_ms = dict(gate.last_ms)
        for rid in route_ids:
            if gate.check(_Route(rid), {}, now) is not None:
                assert longer.check(_Route(rid), {}, now) is not None


def test_note_completions_counts_each_trade():
    gate = sim.Gates(Decimal("10"), 3, 60_000)
    gate.note_completions([{"route_id": "A"}, {"route_id": "A"}, {"route_id": "B"}], 500)
    assert gate.completions == {"A": 2, "B": 1}
    assert gate.last_ms == {"A": 500, "B": 500}
