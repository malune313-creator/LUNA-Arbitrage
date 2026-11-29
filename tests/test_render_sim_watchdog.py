"""Watchdog for the SIMULATED-RULES service: stall detection, thread dump, poll tracking. Paper only."""
import importlib.util
import io
import sys
import threading
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "tools" / "paper_simulation" / "render_sim.py"
_spec = importlib.util.spec_from_file_location("render_sim_watchdog", _PATH)
rs = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = rs
_spec.loader.exec_module(rs)


def test_no_message_while_polls_are_recent():
    assert rs.stall_message(100.0, (90.0, 95.0, False, 3), threshold=60.0) is None


def test_reports_poll_in_progress_too_long():
    msg = rs.stall_message(200.0, (100.0, 90.0, True, 4), threshold=60.0)
    assert msg == "WATCHDOG: poll #5 in progress for 100s"


def test_reports_no_poll_finished_for_too_long():
    msg = rs.stall_message(200.0, (150.0, 100.0, False, 7), threshold=60.0)
    assert msg == "WATCHDOG: no poll finished for 100s (last was #7)"


def test_no_message_before_first_poll():
    assert rs.stall_message(500.0, (None, None, False, 0), threshold=60.0) is None


def test_tracker_counts_begin_and_end_even_on_error():
    ticks = iter([1.0, 2.0, 3.0, 4.0])
    tracker = rs.PollTracker(clock=lambda: next(ticks))
    tracker.begin()
    tracker.end()
    assert tracker.state() == (1.0, 2.0, False, 1)
    tracker.begin()
    assert tracker.state()[2] is True
    tracker.end()
    assert tracker.state()[3] == 2


def test_thread_dump_contains_current_thread_and_frames():
    dump = rs.thread_dump()
    assert "--- thread MainThread ---" in dump
    assert "test_thread_dump_contains_current_thread_and_frames" in dump


def test_watchdog_logs_heartbeat_and_stall_once(monkeypatch):
    tracker = rs.PollTracker(clock=lambda: 0.0)
    tracker.begin()  # started at 0.0, never ends: a stall
    monkeypatch.setattr(rs.time, "monotonic", lambda: 1000.0)
    monkeypatch.setattr(rs.time, "sleep", lambda s: None)
    out = io.StringIO()
    rs.watchdog_loop(tracker, interval=0, threshold=60.0, out=out, max_checks=8)
    text = out.getvalue()
    assert text.count("WATCHDOG: poll #1 in progress") == 1  # reported once per stall episode
    assert text.count("heartbeat polls=0 in_progress=True") == 2  # every 4th of 8 checks
    assert "--- thread" in text
