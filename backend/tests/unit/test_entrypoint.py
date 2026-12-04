from typing import Any

import pytest
import uvicorn

from minecontrol import __main__ as entrypoint


def test_defaults_bind_localhost_single_worker_without_reload() -> None:
    options = entrypoint.uvicorn_options(entrypoint.parse_args([]))

    assert options["host"] == "127.0.0.1"
    assert options["port"] == 8000
    assert options["workers"] == 1
    assert options["reload"] is False
    assert options["app"] == "minecontrol.main:create_app"
    assert options["factory"] is True


def test_port_can_be_overridden() -> None:
    options = entrypoint.uvicorn_options(entrypoint.parse_args(["--port", "8123"]))

    assert options["port"] == 8123


@pytest.mark.parametrize("bad_port", ["0", "65536", "-1", "abc"])
def test_invalid_port_is_rejected(bad_port: str) -> None:
    with pytest.raises(SystemExit):
        entrypoint.parse_args(["--port", bad_port])


def test_host_cannot_be_changed_from_command_line() -> None:
    # The admin API must never be exposed beyond the local machine (MVP rule).
    with pytest.raises(SystemExit):
        entrypoint.parse_args(["--host", "0.0.0.0"])  # noqa: S104


def test_reload_mode_watches_only_the_package_sources() -> None:
    options = entrypoint.uvicorn_options(entrypoint.parse_args(["--reload"]))

    assert options["reload"] is True
    assert options["workers"] == 1
    (reload_dir,) = options["reload_dirs"]
    assert reload_dir.endswith("minecontrol")


def test_main_starts_uvicorn_with_computed_options(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(uvicorn, "run", lambda **kwargs: calls.append(kwargs))

    entrypoint.main(["--port", "8200"])

    assert len(calls) == 1
    assert calls[0]["host"] == "127.0.0.1"
    assert calls[0]["port"] == 8200
