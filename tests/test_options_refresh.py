import json
from decimal import Decimal
from pathlib import Path

from luna.mvp.options_refresh import OPTIONS_URL, OptionsRefresher, SNAPSHOT_FILE

FIXTURE = Path(__file__).resolve().parent.parent / "analysis/nobitex_options/nobitex_options_excerpt_2026-11-27.json"


class _Resp:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _clock(values):
    it = iter(values)
    return lambda: next(it)


def test_success_stores_snapshot_and_reports_agreement(tmp_path):
    calls = []

    def opener(request, timeout):
        calls.append((request.full_url, request.get_method(), timeout))
        return _Resp(FIXTURE.read_bytes())

    r = OptionsRefresher(tmp_path, clock_ms=_clock([1_000]), taker_irt=Decimal("0.0025"),
                         taker_usdt=Decimal("0.0013"), opener=opener)
    summary = r.refresh_if_due()
    assert summary["ok"] is True and summary["markets"] == 7
    assert summary["fee_mismatches"] == []
    assert summary["diff_since_previous"] is None
    assert (tmp_path / SNAPSHOT_FILE).exists()
    assert calls == [(OPTIONS_URL, "GET", 10.0)]


def test_second_fetch_reports_diff_and_respects_interval(tmp_path):
    body = json.loads(FIXTURE.read_text(encoding="utf-8"))
    changed = json.loads(json.dumps(body))
    changed["nobitex"]["amountPrecisions"]["BTCIRT"] = "0.00001"
    responses = iter([json.dumps(body).encode(), json.dumps(changed).encode()])

    r = OptionsRefresher(tmp_path, clock_ms=_clock([1_000, 2_000, 1_000 + 6 * 3600 * 1000]), taker_irt=Decimal("0.0025"),
                         taker_usdt=Decimal("0.0013"), opener=lambda req, timeout: _Resp(next(responses)))
    assert r.refresh_if_due() is not None
    assert r.refresh_if_due() is None  # within the interval: no request
    third = r.refresh_if_due()
    assert third["diff_since_previous"]["precision_changed"] == ["BTCIRT"]


def test_failure_is_reported_and_never_raised(tmp_path):
    def opener(request, timeout):
        raise OSError("network down")

    r = OptionsRefresher(tmp_path, clock_ms=_clock([5_000]), taker_irt=Decimal("0.0025"),
                         taker_usdt=Decimal("0.0013"), opener=opener)
    summary = r.refresh_if_due()
    assert summary == {"ok": False, "fetched_at_ms": 5_000, "error": "OSError"}
    assert not (tmp_path / SNAPSHOT_FILE).exists()


def test_invalid_payload_is_reported_without_writing(tmp_path):
    r = OptionsRefresher(tmp_path, clock_ms=_clock([7_000]), taker_irt=Decimal("0.0025"),
                         taker_usdt=Decimal("0.0013"), opener=lambda req, timeout: _Resp(b'{"status":"failed"}'))
    summary = r.refresh_if_due()
    assert summary["ok"] is False and summary["error"] == "SnapshotError"
    assert not (tmp_path / SNAPSHOT_FILE).exists()


def test_diff_survives_restart_via_stored_snapshot(tmp_path):
    body = json.loads(FIXTURE.read_text(encoding="utf-8"))
    changed = json.loads(json.dumps(body))
    changed["nobitex"]["amountPrecisions"]["BTCIRT"] = "0.00001"
    first = OptionsRefresher(tmp_path, clock_ms=_clock([1_000]), taker_irt=Decimal("0.0025"),
                             taker_usdt=Decimal("0.0013"), opener=lambda req, timeout: _Resp(json.dumps(body).encode()))
    assert first.refresh_if_due()["ok"] is True
    # A new process: the previous snapshot is reloaded from the state directory, so the diff is real.
    restarted = OptionsRefresher(tmp_path, clock_ms=_clock([2_000]), taker_irt=Decimal("0.0025"),
                                 taker_usdt=Decimal("0.0013"), opener=lambda req, timeout: _Resp(json.dumps(changed).encode()))
    summary = restarted.refresh_if_due()
    assert summary["diff_since_previous"]["precision_changed"] == ["BTCIRT"]
    assert summary["diff_since_previous"]["content_changed"] is True


def test_corrupt_stored_snapshot_is_not_used_as_baseline(tmp_path):
    (tmp_path / SNAPSHOT_FILE).write_text("{not json", encoding="utf-8")
    body = FIXTURE.read_bytes()
    r = OptionsRefresher(tmp_path, clock_ms=_clock([3_000]), taker_irt=Decimal("0.0025"),
                         taker_usdt=Decimal("0.0013"), opener=lambda req, timeout: _Resp(body))
    summary = r.refresh_if_due()
    assert summary["ok"] is True
    assert summary["diff_since_previous"] is None
