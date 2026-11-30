"""Recorder follow-up to R-4: truncated bodies count as failures; 429 without backOff waits the minimum."""
import http.client
import io
from urllib.error import HTTPError

import pytest

from luna.nobitex_rest import NobitexRateLimited, NobitexRestError
from luna.recorder import Recorder, RecorderConfig


class _Resp:
    status = 200

    def __init__(self, body=None, exc=None):
        self._body = body
        self._exc = exc

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        if self._exc:
            raise self._exc
        return self._body


def _rec(tmp_path, opener, slept):
    cfg = RecorderConfig(out_dir=tmp_path, base_url="https://apiv2.nobitex.ir")
    return Recorder(cfg, opener=opener, clock_ms=lambda: 1, sleep=slept.append)


def test_truncated_body_is_a_rest_error_not_a_crash(tmp_path):
    slept = []
    rec = _rec(tmp_path, lambda *a, **k: _Resp(exc=http.client.IncompleteRead(b"{")), slept)
    with pytest.raises(NobitexRestError, match="transport"):
        rec._fetch()


def test_429_without_backoff_waits_the_minimum(tmp_path):
    def opener(request, timeout=None):
        raise HTTPError(request.full_url, 429, "rate", {}, io.BytesIO(b"{}"))
    rec = _rec(tmp_path, opener, [])
    with pytest.raises(NobitexRateLimited) as info:
        rec._fetch()
    assert info.value.backoff_seconds == 1.0
