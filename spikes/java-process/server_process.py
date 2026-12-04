"""SPIKE (throwaway): candidate design for running a Minecraft server on Windows.

Popen + reader thread, stop through stdin, PID + create_time identity.
"""

import re
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import psutil

READY = re.compile(r"Done \(\d+[.,]\d+s\)!")
ISOLATED = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
MSMP_SECRET = "spike0123456789abcdefghijklmnopqrstuvwxy"  # 40 alphanumerics

PROPERTIES = f"""\
server-ip=127.0.0.1
server-port=25599
enable-query=false
enable-rcon=false
online-mode=false
level-seed=minecontrol-spike
view-distance=4
simulation-distance=4
management-server-enabled=true
management-server-host=127.0.0.1
management-server-port=25598
management-server-secret={MSMP_SECRET}
management-server-tls-enabled=false
"""


def prepare_server_dir(path: Path) -> None:
    """The user accepted the Minecraft EULA for this spike (asked explicitly)."""
    path.mkdir(parents=True, exist_ok=True)
    (path / "eula.txt").write_text("eula=true\n", encoding="utf-8")
    if not (path / "server.properties").exists():
        (path / "server.properties").write_text(PROPERTIES, encoding="utf-8")


def java_args(java: str, jar: str) -> list[str]:
    return [
        java,
        "-Xms1G",
        "-Xmx2G",
        "-Dfile.encoding=UTF-8",
        "-Dstdout.encoding=UTF-8",
        "-Dstderr.encoding=UTF-8",
        "-Dstdin.encoding=UTF-8",
        "-jar",
        jar,
        "nogui",
    ]


@dataclass
class Identity:
    pid: int
    create_time: float

    def is_alive(self) -> bool:
        """Same PID *and* same creation time: protects against PID reuse."""
        try:
            return psutil.Process(self.pid).create_time() == self.create_time
        except psutil.NoSuchProcess:
            return False


@dataclass
class ServerProcess:
    java: str
    jar: str
    cwd: Path
    isolated: bool = True
    lines: list[str] = field(default_factory=list)
    ready: threading.Event = field(default_factory=threading.Event)
    started_at: float = 0.0
    ready_after: float | None = None
    process: subprocess.Popen[bytes] | None = None
    identity: Identity | None = None

    def start(self) -> None:
        prepare_server_dir(self.cwd)
        self.started_at = time.monotonic()
        self.process = subprocess.Popen(  # noqa: S603 - argument list, no shell
            java_args(self.java, self.jar),
            cwd=self.cwd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=ISOLATED if self.isolated else 0,
        )
        self.identity = Identity(
            self.process.pid, psutil.Process(self.process.pid).create_time()
        )
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        assert self.process and self.process.stdout
        for raw in self.process.stdout:
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            self.lines.append(line)
            if not self.ready.is_set() and READY.search(line):
                self.ready_after = time.monotonic() - self.started_at
                self.ready.set()

    def command(self, text: str) -> None:
        assert self.process and self.process.stdin
        self.process.stdin.write((text + "\n").encode("utf-8"))
        self.process.stdin.flush()

    def stop(self, timeout: float = 60) -> tuple[int | None, float]:
        """Graceful stop. Returns (exit code or None on timeout, seconds)."""
        assert self.process
        begin = time.monotonic()
        self.command("stop")
        try:
            code = self.process.wait(timeout)
        except subprocess.TimeoutExpired:
            return None, time.monotonic() - begin
        return code, time.monotonic() - begin

    def wait_for_line(self, pattern: str, timeout: float) -> str | None:
        regex = re.compile(pattern)
        end = time.monotonic() + timeout
        seen = 0
        while time.monotonic() < end:
            for line in self.lines[seen:]:
                if regex.search(line):
                    return line
            seen = len(self.lines)
            time.sleep(0.1)
        return None
