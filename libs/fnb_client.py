"""Minimal raw-socket client exposed as a Robot Framework library.

Robot Framework ships a built-in ``Telnet`` library, but it depends on the
standard-library ``telnetlib`` module, which was removed in Python 3.13
(PEP 594). Rather than pin the project to an older interpreter, this talks to
the FNB mock mainframe (mock_server/fnb_mock_server.py) directly over a plain
TCP socket using the same line-based protocol.
"""

import socket

from robot.utils import timestr_to_secs

SCREEN_MARKER = b"@@SCREEN-END@@"


class fnb_client:

    def __init__(self):
        self._sock = None
        self._buffer = b""

    def open_fnb_connection(self, host, port, timeout="10 seconds"):
        self._sock = socket.create_connection((host, int(port)), timeout=timestr_to_secs(timeout))
        self._buffer = b""
        return self._read_until_marker()

    def fnb_transaction(self, command):
        self._sock.sendall(f"{command}\n".encode("utf-8"))
        return self._read_until_marker()

    def close_fnb_connection(self):
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None
                self._buffer = b""

    def _read_until_marker(self):
        while SCREEN_MARKER not in self._buffer:
            chunk = self._sock.recv(4096)
            if not chunk:
                break
            self._buffer += chunk
        idx = self._buffer.find(SCREEN_MARKER)
        if idx == -1:
            screen, self._buffer = self._buffer, b""
        else:
            end = idx + len(SCREEN_MARKER)
            screen, self._buffer = self._buffer[:end], self._buffer[end:]
        return screen.decode("utf-8", errors="replace")
