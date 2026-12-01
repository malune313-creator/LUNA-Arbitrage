from decimal import Decimal as D

from luna.controls import PnlLedger
from luna.cycle_state import CycleState, PaperCycleStore
from luna.portfolio import PaperPortfolio
from luna.settlement import settle_paper_cycle

def setup(tmp_path, irr="1000"):
    pf = PaperPortfolio(tmp_path / "pf.db")
    pf.set_balance("IRT", D(irr))
    return pf, PaperCycleStore(tmp_path / "c.db"), PnlLedger(tmp_path / "pnl.db")

def test_profitable_cycle_settles_and_records_realized_pnl(tmp_path):
    pf, cycles, ledger = setup(tmp_path)
    out = settle_paper_cycle(cycle_id="c1", route_id="r", accounting_asset="IRT", initial_amount=D("1000"),
                             final_amount=D("1060.5"), utc_day="2026-11-20", portfolio=pf, cycles=cycles, ledger=ledger)
    assert out.state is CycleState.COMPLETED and out.net_profit == D("60.5")
    assert pf.available_balance("IRT") == D("1060.5")
    assert ledger.realized_on("2026-11-20", "IRT") == D("60.5")
    assert cycles.get("c1").details == {"net_profit": "60.5"}

def test_loss_settles_and_is_recorded_negative(tmp_path):
    pf, cycles, ledger = setup(tmp_path)
    settle_paper_cycle(cycle_id="c1", route_id="r", accounting_asset="IRT", initial_amount=D("1000"),
                       final_amount=D("990"), utc_day="2026-11-20", portfolio=pf, cycles=cycles, ledger=ledger)
    assert ledger.realized_on("2026-11-20", "IRT") == D("-10")
    assert pf.available_balance("IRT") == D("990")

def test_insufficient_balance_rejects_without_moving_funds(tmp_path):
    pf, cycles, ledger = setup(tmp_path, irr="500")
    out = settle_paper_cycle(cycle_id="c1", route_id="r", accounting_asset="IRT", initial_amount=D("1000"),
                             final_amount=D("1060"), utc_day="2026-11-20", portfolio=pf, cycles=cycles, ledger=ledger)
    assert out.state is CycleState.REJECTED
    assert pf.available_balance("IRT") == D("500")
    assert ledger.realized_on("2026-11-20", "IRT") == D("0")

def test_replaying_a_terminal_cycle_is_a_noop(tmp_path):
    pf, cycles, ledger = setup(tmp_path)
    kwargs = dict(cycle_id="c1", route_id="r", accounting_asset="IRT", initial_amount=D("1000"),
                  final_amount=D("1060.5"), utc_day="2026-11-20", portfolio=pf, cycles=cycles, ledger=ledger)
    settle_paper_cycle(**kwargs)
    again = settle_paper_cycle(**kwargs)
    assert again.reason == "ALREADY_TERMINAL"
    assert pf.available_balance("IRT") == D("1060.5")
    assert ledger.realized_on("2026-11-20", "IRT") == D("60.5")

def test_restart_mid_cycle_keeps_reservation_and_state(tmp_path):
    pf, cycles, ledger = setup(tmp_path)
    cycles.create("c1", "batch:c1", "r")
    pf.reserve_many("batch:c1", {"IRT": D("1000")})
    del pf, cycles
    reopened = PaperPortfolio(tmp_path / "pf.db")
    assert reopened.available_balance("IRT") == D("0")
    assert PaperCycleStore(tmp_path / "c.db").get("c1").state is CycleState.CREATED


def test_interrupted_settlement_rolls_back_at_each_write_boundary(tmp_path):
    from unittest.mock import patch

    for boundary in ("balance", "pnl", "completed"):
        work = tmp_path / boundary
        work.mkdir()
        pf, cycles, ledger = setup(work)
        args = dict(cycle_id="c1", route_id="r", accounting_asset="IRT",
                    initial_amount=D("1000"), final_amount=D("1060.5"), utc_day="2026-11-20",
                    portfolio=pf, cycles=cycles, ledger=ledger)
        owner, method = {
            "balance": (pf, "settle_many"), "pnl": (ledger, "record"),
            "completed": (cycles, "transition"),
        }[boundary]
        original = getattr(owner, method)

        def interrupt_after_write(*a, **kw):
            result = original(*a, **kw)
            if boundary != "completed" or a[2] is CycleState.COMPLETED:
                raise RuntimeError("injected interruption")
            return result

        with patch.object(owner, method, interrupt_after_write):
            try:
                settle_paper_cycle(**args)
            except RuntimeError as exc:
                assert str(exc) == "injected interruption"
            else:
                raise AssertionError("fault injection was not reached")
        assert pf.available_balance("IRT") == D("1000")
        assert ledger.realized_on("2026-11-20", "IRT") == D("0")
        try:
            cycles.get("c1")
        except KeyError:
            pass
        else:
            raise AssertionError("cycle write survived rollback")

        ledger.close()
        args.update(portfolio=PaperPortfolio(work / "pf.db"),
                    cycles=PaperCycleStore(work / "c.db"), ledger=PnlLedger(work / "pnl.db"))
        assert settle_paper_cycle(**args).state is CycleState.COMPLETED
        assert settle_paper_cycle(**args).reason == "ALREADY_TERMINAL"
        assert args["portfolio"].available_balance("IRT") == D("1060.5")
        assert args["ledger"].realized_on("2026-11-20", "IRT") == D("60.5")
        args["ledger"].close()


def test_restored_legacy_partial_balance_write_requires_reconciliation(tmp_path):
    import sqlite3
    from contextlib import closing

    original = tmp_path / "original"
    restored = tmp_path / "restored"
    original.mkdir()
    restored.mkdir()
    pf, cycles, ledger = setup(original)
    snap = cycles.create("c1", "batch:c1", "r")
    pf.reserve_many("batch:c1", {"IRT": D("1000")})
    for target in (CycleState.RESERVED, CycleState.RUNNING, CycleState.FILLED):
        snap = cycles.transition("c1", target.value, target, expected_version=snap.version)
    pf.settle_many("batch:c1", "settle:c1", {"IRT": D("60.5")})
    ledger.close()

    for name in ("pf.db", "c.db", "pnl.db"):
        with closing(sqlite3.connect(original / name)) as source, closing(sqlite3.connect(restored / name)) as target:
            source.backup(target)
            assert target.execute("PRAGMA integrity_check").fetchone() == ("ok",)

    restored_pf = PaperPortfolio(restored / "pf.db")
    restored_cycles = PaperCycleStore(restored / "c.db")
    restored_ledger = PnlLedger(restored / "pnl.db")
    outcome = settle_paper_cycle(
        cycle_id="c1", route_id="r", accounting_asset="IRT", initial_amount=D("1000"),
        final_amount=D("1060.5"), utc_day="2026-11-20", portfolio=restored_pf, cycles=restored_cycles, ledger=restored_ledger,
    )
    assert outcome.state is CycleState.NEEDS_RECONCILIATION
    assert restored_pf.available_balance("IRT") == D("1060.5")
    assert restored_ledger.realized_on("2026-11-20", "IRT") == D("0")
    assert restored_cycles.get("c1").state is CycleState.NEEDS_RECONCILIATION
    assert cycles.get("c1").state is CycleState.FILLED
    restored_ledger.close()


def test_concurrent_duplicate_settlement_commits_once_in_shared_database(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    path = tmp_path / "paper.db"
    pf = PaperPortfolio(path)
    pf.set_balance("IRT", D("1000"))
    PaperCycleStore(path)
    PnlLedger(path).close()
    ready = Barrier(2)

    def settle():
        portfolio = PaperPortfolio(path)
        cycles = PaperCycleStore(path)
        ledger = PnlLedger(path)
        try:
            ready.wait(timeout=5)
            return settle_paper_cycle(
                cycle_id="c1", route_id="r", accounting_asset="IRT",
                initial_amount=D("1000"), final_amount=D("1060.5"), utc_day="2026-11-20",
                portfolio=portfolio, cycles=cycles, ledger=ledger,
            ).reason
        finally:
            ledger.close()

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(lambda _: settle(), range(2))) == ["ALREADY_TERMINAL", "SETTLED"]
    assert pf.available_balance("IRT") == D("1060.5")
    ledger = PnlLedger(path)
    assert ledger.realized_on("2026-11-20", "IRT") == D("60.5")
    ledger.close()
