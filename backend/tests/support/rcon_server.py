"""A small RCON server that answers as Minecraft does, for the tests (ADR 0104)."""

import socket
import struct
import threading
import time
from collections.abc import Callable


class FakeRcon:
    def __init__(self, answer: Callable[[str], str], password: str = "minecontrol-test") -> None:  # noqa: S107
        self.answer = answer
        self.password = password
        self.delay = 0.0
        self.connections = 0
        self.asked: list[str] = []
        self._listener = socket.create_server(("127.0.0.1", 0))
        self.port: int = self._listener.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def close(self) -> None:
        self._listener.close()

    def _accept(self) -> None:
        while True:
            try:
                connection, _ = self._listener.accept()
            except OSError:
                return
            self.connections += 1
            threading.Thread(target=self._serve, args=(connection,), daemon=True).start()

    def _serve(self, connection: socket.socket) -> None:
        with connection:
            try:
                while head := connection.recv(12, socket.MSG_WAITALL):
                    length, number, kind = struct.unpack("<iii", head)
                    text = connection.recv(length - 8, socket.MSG_WAITALL)[:-2].decode()
                    if kind == 3:
                        good = text == self.password
                        self._send(connection, number if good else -1, 2, "")
                        continue
                    self.asked.append(text)
                    time.sleep(self.delay)
                    answer = self.answer(text)
                    while True:  # by parts of 4096 characters, as Minecraft
                        self._send(connection, number, 0, answer[:4096])
                        if len(answer) < 4096:
                            break
                        answer = answer[4096:]
            except OSError:
                return

    @staticmethod
    def _send(connection: socket.socket, number: int, kind: int, text: str) -> None:
        body = text.encode()
        connection.sendall(struct.pack("<iii", len(body) + 10, number, kind) + body + b"\0\0")
