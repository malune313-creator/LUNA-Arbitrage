"""The SIMULATED-RULES service: labels, separate state, injected synthetic rules, no live rules file."""
import importlib.util
import json
import sys
import tempfile
from decimal import Decimal as D
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "tools" / "paper_simulation" / "render_sim.py"
_spec = importlib.util.spec_from_file_location("render_sim", _PATH)
rs = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = rs
_spec.loader.exec_module(rs)

from luna.mvp.config import MvpConfig  # noqa: E402


def test_sim_service_labels_status_and_uses_synthetic_rules_only():
    with tempfile.TemporaryDirectory() as d:
        cfg = MvpConfig(state_dir=Path(d), dashboard_token="t" * 16, max_trade_irt=D("30000000"), max_trade_usdt=D("50"))
        gates = rs.sim.Gates(rs.sim.MAX_SLIPPAGE_BPS, rs.sim.MAX_REPEATS_PER_ROUTE, rs.sim.RECURRENCE_COOLDOWN_MS)
        svc = rs.SimService(cfg, gates)
        assert cfg.market_rules_path is None  # the live rules file is never read by this service
        assert set(svc._rules) == set(rs.sim.SYNTHETIC_RULES)
        svc._publish_status()
        doc = json.loads(cfg.status_path.read_text(encoding="utf-8"))
        assert doc["labels"]["mode"] == "SIMULATED RULES"
        assert doc["execution_blocked_reason"] is None  # paper simulation is not blocked
        assert doc["execution_note"].startswith("SIMULATED RULES")
        assert doc["simulation"]["max_slippage_bps"] == "10"
        svc.close()


def test_sim_state_is_a_separate_directory():
    with tempfile.TemporaryDirectory() as d:
        cfg = MvpConfig(state_dir=Path(d), dashboard_token="t" * 16)
        assert cfg.ledger_path.parent == Path(d)
