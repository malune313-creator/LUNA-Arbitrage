import base64
import hashlib
import json
import socket
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "nobitex_ws_recorder"))
import recorder  # noqa: E402
from luna.mvp import wsclient  # noqa: E402
from luna.mvp.wsclient import WsConnection, WsError, encode_frame  # noqa: E402

# Test-only local server: plain ws:// on 127.0.0.1. It never contacts the exchange.


class FakeSock:
    def __init__(self, data: bytes):
        self._data = data
    def recv(self, n):
        chunk, self._data = self._data[:n], self._data[n:]
        return chunk


@pytest.mark.parametrize("size", [0, 5, 125, 126, 300, 65536])
def test_frame_roundtrip_all_length_forms(size):
    payload = bytes(i % 251 for i in range(size))
    conn = WsConnection(FakeSock(encode_frame(0x1, payload, mask=False)))
    opcode, fin, got = conn._read_frame()
    assert (opcode, fin, got) == (0x1, True, payload)


def test_masked_client_frame_is_unmasked_by_reader():
    conn = WsConnection(FakeSock(encode_frame(0x1, b"hello", mask=True)))
    assert conn._read_frame()[2] == b"hello"


def _server_accept(sock: socket.socket, *, bad_accept: bool = False) -> None:
    head = b""
    while b"\r\n\r\n" not in head:
        head += sock.recv(4096)
    key = [l.split(":", 1)[1].strip() for l in head.decode().split("\r\n") if l.lower().startswith("sec-websocket-key")][0]
    accept = base64.b64encode(hashlib.sha1((key + wsclient.GUID).encode()).digest()).decode()
    if bad_accept:
        accept = "AAAA"
    sock.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  f"Sec-WebSocket-Accept: {accept}\r\n\r\n").encode())


def _read_client_text(sock: socket.socket) -> str:
    reader = WsConnection(sock)
    _, _, payload = reader._read_frame()
    return payload.decode()


def _serve(script, *, bad_accept=False):
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(4)
    port = listener.getsockname()[1]

    def handle():
        sock, _ = listener.accept()
        _server_accept(sock, bad_accept=bad_accept)
        try:
            script(sock)
        finally:
            sock.close()
            listener.close()

    thread = threading.Thread(target=handle, daemon=True)
    thread.start()
    return f"ws://127.0.0.1:{port}/connection/websocket"


def test_handshake_rejects_wrong_accept_key():
    url = _serve(lambda s: None, bad_accept=True)
    with pytest.raises(WsError, match="accept key"):
        WsConnection.connect(url, timeout=3)


def test_recorder_stores_raw_frames_and_answers_keepalive(tmp_path):
    seen = []

    def script(sock):
        seen.append(_read_client_text(sock))  # connect
        seen.append(_read_client_text(sock))  # subscribe
        sock.sendall(encode_frame(0x1, b'{"id":1,"connect":{}}', mask=False))
        sock.sendall(encode_frame(0x1, b'{"id":2,"subscribe":{}}', mask=False))
        sock.sendall(encode_frame(0x1, b'{"push":{"channel":"public:orderbook-BTCIRT","pub":{"data":{"bids":[],"asks":[],"lastUpdate":1}}}}', mask=False))
        sock.sendall(encode_frame(0x1, b"{}", mask=False))  # keepalive ping
        seen.append(_read_client_text(sock))  # keepalive pong
        sock.sendall(encode_frame(0x8, b"", mask=False))

    url = _serve(script)
    cfg = recorder.RecorderConfig(channels=["public:orderbook-BTCIRT"], out_dir=tmp_path, url=url,
                                  max_reconnects=0, duration_s=None)
    cfg.url = url
    stats = recorder.run(cfg, sleep=lambda s: None)
    assert json.loads(seen[0]) == {"id": 1, "connect": {}}
    assert json.loads(seen[1]) == {"id": 2, "subscribe": {"channel": "public:orderbook-BTCIRT"}}
    assert seen[2] == "{}"
    lines = [json.loads(l) for f in stats.files for l in Path(f).read_text().splitlines()]
    events = [l["event"] for l in lines]
    assert events[0] == "connected" and "connect_reply" in events and "subscribe_reply" in events
    pub = next(l for l in lines if l["event"] == "publication")
    assert pub["raw"].startswith('{"push"') and pub["parsed"] is True
    assert "ping_or_empty" in events and "server_close" in events
    assert stats.frames >= 3


def test_only_public_channels_are_accepted():
    with pytest.raises(ValueError, match="public"):
        recorder.RecorderConfig(channels=["private:trades#abc"], out_dir=Path("x"))


def test_channel_limit_enforced():
    with pytest.raises(ValueError):
        recorder.RecorderConfig(channels=[f"public:orderbook-X{i}" for i in range(451)], out_dir=Path("x"))
