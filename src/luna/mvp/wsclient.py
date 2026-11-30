"""Minimal RFC 6455 client (stdlib only) for text frames. Client frames are masked; server frames are not.

Scope: handshake validation, text/binary/continuation reassembly, ping/pong and close handling.
No compression, no extensions. Not a general-purpose library.
"""
from __future__ import annotations

import base64
import hashlib
import os
import socket
import ssl
import struct
from urllib.parse import urlsplit

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_FRAME_BYTES = 8 * 1024 * 1024  # a full order book is far below this; larger is treated as an error


class WsError(RuntimeError):
    pass


def _accept_key(key: str) -> str:
    return base64.b64encode(hashlib.sha1((key + GUID).encode("ascii")).digest()).decode("ascii")


def encode_frame(opcode: int, payload: bytes, *, mask: bool = True) -> bytes:
    head = bytes([0x80 | opcode])
    length = len(payload)
    mask_bit = 0x80 if mask else 0
    if length < 126:
        head += bytes([mask_bit | length])
    elif length < 65536:
        head += bytes([mask_bit | 126]) + struct.pack("!H", length)
    else:
        head += bytes([mask_bit | 127]) + struct.pack("!Q", length)
    if not mask:
        return head + payload
    key = os.urandom(4)
    masked = bytes(b ^ key[i % 4] for i, b in enumerate(payload))
    return head + key + masked


class WsConnection:
    def __init__(self, sock) -> None:
        self._sock = sock
        self._buffer = b""

    @classmethod
    def connect(cls, url: str, *, timeout: float = 10.0, extra_headers: dict | None = None) -> "WsConnection":
        parts = urlsplit(url)
        if parts.scheme not in ("ws", "wss"):
            raise WsError("URL must use ws:// or wss://")
        port = parts.port or (443 if parts.scheme == "wss" else 80)
        raw = socket.create_connection((parts.hostname, port), timeout=timeout)
        sock = raw
        if parts.scheme == "wss":
            sock = ssl.create_default_context().wrap_socket(raw, server_hostname=parts.hostname)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        headers = {"Host": parts.netloc, "Upgrade": "websocket", "Connection": "Upgrade",
                   "Sec-WebSocket-Key": key, "Sec-WebSocket-Version": "13"}
        headers.update(extra_headers or {})
        request = f"GET {path} HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in headers.items()) + "\r\n"
        sock.sendall(request.encode("ascii"))
        conn = cls(sock)
        status_line, response_headers = conn._read_http_head()
        if not status_line.startswith("HTTP/1.1 101"):
            sock.close()
            raise WsError(f"handshake rejected: {status_line.split(' ', 2)[1] if ' ' in status_line else 'unknown'}")
        if response_headers.get("sec-websocket-accept") != _accept_key(key):
            sock.close()
            raise WsError("handshake accept key mismatch")
        return conn

    def _read_http_head(self) -> tuple[str, dict]:
        while b"\r\n\r\n" not in self._buffer:
            chunk = self._sock.recv(4096)
            if not chunk:
                raise WsError("connection closed during handshake")
            self._buffer += chunk
            if len(self._buffer) > 65536:
                raise WsError("handshake response too large")
        head, self._buffer = self._buffer.split(b"\r\n\r\n", 1)
        lines = head.decode("latin-1").split("\r\n")
        headers = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()
        return lines[0], headers

    def _recv_exact(self, n: int) -> bytes:
        while len(self._buffer) < n:
            chunk = self._sock.recv(65536)
            if not chunk:
                raise WsError("connection closed")
            self._buffer += chunk
        data, self._buffer = self._buffer[:n], self._buffer[n:]
        return data

    def _read_frame(self) -> tuple[int, bool, bytes]:
        b1, b2 = self._recv_exact(2)
        fin = bool(b1 & 0x80)
        opcode = b1 & 0x0F
        if b1 & 0x70:
            raise WsError("reserved bits set without a negotiated extension")
        masked = bool(b2 & 0x80)
        length = b2 & 0x7F
        if length == 126:
            length = struct.unpack("!H", self._recv_exact(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", self._recv_exact(8))[0]
        if length > MAX_FRAME_BYTES:
            raise WsError("frame exceeds size limit")
        key = self._recv_exact(4) if masked else None
        payload = self._recv_exact(length) if length else b""
        if key:
            payload = bytes(b ^ key[i % 4] for i, b in enumerate(payload))
        return opcode, fin, payload

    def recv_message(self) -> tuple[str, str]:
        """Return (kind, text). kind is 'text' or 'close'. Ping frames are answered automatically."""
        fragments = b""
        message_opcode = None
        while True:
            opcode, fin, payload = self._read_frame()
            if opcode == 0x9:
                self.send_frame(0xA, payload)
                continue
            if opcode == 0xA:
                continue
            if opcode == 0x8:
                self.close_quietly()
                return "close", payload.decode("utf-8", "replace")
            if opcode in (0x1, 0x2):
                message_opcode = opcode
                fragments = payload
            elif opcode == 0x0:
                if message_opcode is None:
                    raise WsError("continuation without a started message")
                fragments += payload
            else:
                raise WsError(f"unsupported opcode {opcode}")
            if len(fragments) > MAX_FRAME_BYTES:
                raise WsError("message exceeds size limit")
            if fin:
                return "text", fragments.decode("utf-8")

    def send_frame(self, opcode: int, payload: bytes = b"") -> None:
        self._sock.sendall(encode_frame(opcode, payload, mask=True))

    def send_text(self, text: str) -> None:
        self.send_frame(0x1, text.encode("utf-8"))

    def close_quietly(self) -> None:
        try:
            self.send_frame(0x8, b"")
        except OSError:
            pass
        try:
            self._sock.close()
        except OSError:
            pass
