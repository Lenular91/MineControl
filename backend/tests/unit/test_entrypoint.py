import os
from typing import Any

import pytest
import uvicorn

from minecontrol import __main__ as entrypoint
from minecontrol.core.config import Settings


def _options(argv: list[str]) -> dict[str, Any]:
    return entrypoint.uvicorn_options(entrypoint.parse_args(argv), Settings())


def test_defaults_bind_localhost_single_worker_without_reload() -> None:
    options = _options([])

    assert options["host"] == "127.0.0.1"
    assert options["port"] == 8000
    assert options["workers"] == 1
    assert options["reload"] is False
    assert options["app"] == "minecontrol.main:create_app"
    assert options["factory"] is True


def test_port_can_be_overridden_on_command_line() -> None:
    assert _options(["--port", "8123"])["port"] == 8123


def test_port_comes_from_settings_when_not_given(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MINECONTROL_PORT", "8300")

    assert _options([])["port"] == 8300


def test_command_line_port_wins_over_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MINECONTROL_PORT", "8300")

    assert _options(["--port", "8123"])["port"] == 8123


@pytest.mark.parametrize("bad_port", ["0", "65536", "-1", "abc"])
def test_invalid_port_is_rejected(bad_port: str) -> None:
    with pytest.raises(SystemExit):
        entrypoint.parse_args(["--port", bad_port])


def test_host_cannot_be_changed_from_command_line() -> None:
    # The admin API must never be exposed beyond the local machine (MVP rule).
    with pytest.raises(SystemExit):
        entrypoint.parse_args(["--host", "0.0.0.0"])  # noqa: S104


def test_reload_mode_watches_only_the_package_sources() -> None:
    options = _options(["--reload"])

    assert options["reload"] is True
    assert options["workers"] == 1
    (reload_dir,) = options["reload_dirs"]
    assert reload_dir.endswith("minecontrol")


def test_invalid_settings_exit_with_readable_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MINECONTROL_DATA_DIR", "relative\\folder")
    monkeypatch.setattr(uvicorn, "run", lambda **_: pytest.fail("server must not start"))

    with pytest.raises(SystemExit) as exc_info:
        entrypoint.main([])

    message = str(exc_info.value.code)
    assert "Invalid MineControl configuration" in message
    assert "MINECONTROL_DATA_DIR" in message


def test_main_starts_uvicorn_with_computed_options(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(uvicorn, "run", lambda **kwargs: calls.append(kwargs))

    entrypoint.main(["--port", "8200"])

    assert len(calls) == 1
    assert calls[0]["host"] == "127.0.0.1"
    assert calls[0]["port"] == 8200


def test_main_exposes_effective_port_to_the_app_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    # uvicorn builds the app itself (factory, possibly in a reload subprocess): the
    # port chosen on the command line must reach Settings for the Origin allowlist.
    monkeypatch.setenv("MINECONTROL_PORT", "8000")  # restored after the test
    monkeypatch.setattr(uvicorn, "run", lambda **_: None)

    entrypoint.main(["--port", "8200"])

    assert os.environ["MINECONTROL_PORT"] == "8200"
    assert Settings().port == 8200
