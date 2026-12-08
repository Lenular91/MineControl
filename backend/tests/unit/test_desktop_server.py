"""The backend in a background thread (desktop/server.py)."""

import logging
import socket
from pathlib import Path

import httpx2
import pytest

from minecontrol.core.config import Settings
from minecontrol.desktop.server import (
    BackgroundServer,
    LaunchError,
    configure_logging,
    port_is_free,
)
from minecontrol.services.processes import ProcessManager


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def _settings(tmp_path: Path, port: int) -> Settings:
    return Settings(data_dir=tmp_path / "Data", port=port)


def test_server_starts_answers_and_stops(tmp_path: Path) -> None:
    server = BackgroundServer(_settings(tmp_path, _free_port()))
    server.start()
    try:
        assert server.running is True
        assert server.url.startswith("http://127.0.0.1:")
        assert httpx2.get(f"{server.url}api/v1/health").status_code == 200
    finally:
        server.stop()
    assert server.running is False


def test_stop_runs_application_shutdown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    original = ProcessManager.shutdown

    def spy(self: ProcessManager, timeout: float | None = None) -> None:
        calls.append("processes")
        original(self, timeout)

    monkeypatch.setattr(ProcessManager, "shutdown", spy)
    server = BackgroundServer(_settings(tmp_path, _free_port()))
    server.start()
    server.stop()
    assert calls == ["processes"]


def test_port_taken_raises_launch_error(tmp_path: Path) -> None:
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        assert port_is_free(port) is False
        with pytest.raises(LaunchError, match=f"port {port}") as raised:
            BackgroundServer(_settings(tmp_path, port)).start()
    assert "start.cmd" in raised.value.message


def test_logs_go_to_data_dir_with_unicode_path(tmp_path: Path) -> None:
    logs = tmp_path / "Clément Dupont" / "logs"
    path = configure_logging(logs)
    try:
        logging.getLogger("minecontrol").warning("é")
        assert path == logs / "minecontrol.log"
        assert "é" in path.read_text(encoding="utf-8")
    finally:
        configure_logging(None)
