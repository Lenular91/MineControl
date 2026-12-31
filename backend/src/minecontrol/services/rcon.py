"""Questions asked to a running server without a line in its console (ADR 0104).

Minecraft's own remote console (RCON) answers each command to whoever asked: nothing is
written in the console nor in the log. MineControl only ever talks to 127.0.0.1, to a port
that the server's own process listens on (``vitals_setup``).

One connection is kept for a whole run: the server writes a line in its console each time
somebody connects.
"""

import contextlib
import socket
import struct
import threading

TIMEOUT = 2.0  # seconds: the answer waits for the end of the tick that is running
_LOGIN, _COMMAND = 3, 2
_PART = 4096  # an answer longer than that comes in several packets
_MAX_ANSWER = 1024 * 1024
_MAX_PACKET = _PART * 4 + 10  # its characters may take four bytes each
_HEAD = struct.Struct("<iii")  # length of what follows, id, kind


class RconError(Exception):
    """No answer: the server is stopping, stands still, or refused the password."""


class RconClient:
    def __init__(self, port: int, password: str, *, timeout: float = TIMEOUT) -> None:
        self.port = port
        self._password = password
        self.timeout = timeout
        self._socket: socket.socket | None = None
        self._id = 0
        self._lock = threading.Lock()

    def ask(self, command: str) -> str:
        """The whole answer. A failure closes the connection: the next question opens another
        one, so that a late answer is never taken for the next one's."""
        with self._lock:
            try:
                if self._socket is None:
                    self._socket = self._open()
                return self._exchange(self._socket, _COMMAND, command)
            except (OSError, struct.error) as exc:
                self._close()
                raise RconError(str(exc) or type(exc).__name__) from exc
            except RconError:
                self._close()
                raise

    def close(self) -> None:
        with self._lock:
            self._close()

    def _open(self) -> socket.socket:
        connection = socket.create_connection(("127.0.0.1", self.port), timeout=self.timeout)
        try:
            self._exchange(connection, _LOGIN, self._password)
        except BaseException:
            connection.close()
            raise
        return connection

    def _exchange(self, connection: socket.socket, kind: int, text: str) -> str:
        self._id = self._id % 1_000_000 + 1
        body = text.encode("utf-8")
        connection.sendall(_HEAD.pack(len(body) + 10, self._id, kind) + body + b"\0\0")
        parts: list[bytes] = []
        while True:
            part = self._packet(connection)
            parts.append(part)
            if len(part.decode("utf-8", errors="replace")) < _PART:
                return b"".join(parts).decode("utf-8", errors="replace")
            if sum(map(len, parts)) > _MAX_ANSWER:
                raise RconError("the answer is too long")

    def _packet(self, connection: socket.socket) -> bytes:
        length, answered, _ = _HEAD.unpack(self._read(connection, _HEAD.size))
        if not 10 <= length <= _MAX_PACKET:
            raise RconError("not an answer")
        body = self._read(connection, length - 8)
        if answered != self._id:  # -1: the password was refused
            raise RconError("refused")
        return body[:-2]

    @staticmethod
    def _read(connection: socket.socket, size: int) -> bytes:
        data = b""
        while len(data) < size:
            more = connection.recv(size - len(data))
            if not more:
                raise RconError("closed by the server")
            data += more
        return data

    def _close(self) -> None:
        if self._socket is not None:
            with contextlib.suppress(OSError):
                self._socket.close()
        self._socket = None
