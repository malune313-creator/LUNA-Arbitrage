"""Regression coverage for the combined Luna poller and dashboard."""
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from luna.mvp import __main__ as cli


@pytest.mark.parametrize("stage", ["construct", "start_ws", "run", "close"])
def test_all_shuts_down_dashboard_on_poller_failure(monkeypatch, capsys, stage):
    stopped = Event()
    server = Mock(server_address=("localhost", 8000))
    server.shutdown.side_effect = stopped.set

    def serve_forever():
        assert stopped.wait(timeout=5), "poller failed to stop the dashboard"

    server.serve_forever.side_effect = serve_forever
    monkeypatch.setattr(cli, "make_server", Mock(return_value=server))
    service = Mock()
    factory = Mock(return_value=service)
    failing_call = factory if stage == "construct" else getattr(service, stage)
    failing_call.side_effect = RuntimeError(stage)
    monkeypatch.setattr(cli, "LunaService", factory)

    assert cli.cmd_all(SimpleNamespace(dashboard_host="localhost"), None) == 1

    assert f"poller stopped: RuntimeError: {stage}" in capsys.readouterr().err
    server.shutdown.assert_called_once_with()
    server.server_close.assert_called_once_with()
    if stage == "construct":
        service.close.assert_not_called()
    else:
        service.close.assert_called_once_with()
    if stage == "start_ws":
        service.run.assert_not_called()
