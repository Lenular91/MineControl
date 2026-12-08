"""Tailscale Serve, driven with fixed commands (services/tailscale.py)."""

import json
from pathlib import Path

import pytest

from minecontrol.services.tailscale import (
    CommandResult,
    Tailscale,
    TailscaleError,
    TailscaleState,
)

EXE = Path(r"C:\Program Files\Tailscale\tailscale.exe")


class FakeRunner:
    def __init__(self, *results: CommandResult) -> None:
        self.results = list(results)
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str], timeout: float) -> CommandResult:
        self.calls.append(argv)
        return self.results.pop(0)


def _status(state: str, dns: str = "pc.tail1234.ts.net.") -> CommandResult:
    return CommandResult(0, json.dumps({"BackendState": state, "Self": {"DNSName": dns}}))


def _serve_status(target: str | None) -> CommandResult:
    if target is None:
        return CommandResult(0, "{}")
    config = {
        "TCP": {"443": {"HTTPS": True}},
        "Web": {"pc.tail1234.ts.net:443": {"Handlers": {"/": {"Proxy": target}}}},
    }
    return CommandResult(0, json.dumps(config))


def test_not_installed() -> None:
    runner = FakeRunner()
    status = Tailscale(8123, runner=runner, executable=None).status()
    assert status.state == TailscaleState.NOT_INSTALLED
    assert status.dns_name is None
    assert status.serving is False
    assert runner.calls == []


def test_running_status_gives_dns_name() -> None:
    runner = FakeRunner(_status("Running"), _serve_status("http://127.0.0.1:8123"))
    status = Tailscale(8123, runner=runner, executable=EXE).status()
    assert status.state == TailscaleState.RUNNING
    assert status.dns_name == "pc.tail1234.ts.net"
    assert status.serving is True
    assert runner.calls == [
        [str(EXE), "status", "--json"],
        [str(EXE), "serve", "status", "--json"],
    ]


def test_serving_another_port_is_not_ours() -> None:
    runner = FakeRunner(_status("Running"), _serve_status("http://127.0.0.1:9999"))
    assert Tailscale(8123, runner=runner, executable=EXE).status().serving is False


def test_logged_out() -> None:
    runner = FakeRunner(_status("NeedsLogin", ""))
    status = Tailscale(8123, runner=runner, executable=EXE).status()
    assert status.state == TailscaleState.LOGGED_OUT
    assert status.dns_name is None


def test_service_not_running() -> None:
    runner = FakeRunner(CommandResult(1, "failed to connect to local tailscaled"))
    assert Tailscale(8123, runner=runner, executable=EXE).status().state == TailscaleState.STOPPED


def test_serve_runs_fixed_command() -> None:
    runner = FakeRunner(CommandResult(0, "Available within your tailnet: ..."))
    Tailscale(8123, runner=runner, executable=EXE).serve()
    assert runner.calls == [
        [str(EXE), "serve", "--bg", "--https=443", "http://127.0.0.1:8123"],
    ]


def test_stop_serving_runs_fixed_command() -> None:
    runner = FakeRunner(CommandResult(0, ""))
    Tailscale(8123, runner=runner, executable=EXE).stop_serving()
    assert runner.calls == [[str(EXE), "serve", "--https=443", "off"]]


def test_https_not_enabled_returns_consent_link() -> None:
    output = (
        "Serve is not enabled on your tailnet.\nTo enable, visit:\n\n"
        "         https://login.tailscale.com/f/serve?node=abc123\n"
    )
    for result in (CommandResult(None, output), CommandResult(1, output)):
        runner = FakeRunner(result)
        with pytest.raises(TailscaleError) as raised:
            Tailscale(8123, runner=runner, executable=EXE).serve()
        assert raised.value.code == "tailscale_https_disabled"
        assert raised.value.consent_url == "https://login.tailscale.com/f/serve?node=abc123"


def test_timeout_without_link() -> None:
    runner = FakeRunner(CommandResult(None, ""))
    with pytest.raises(TailscaleError) as raised:
        Tailscale(8123, runner=runner, executable=EXE).serve()
    assert raised.value.code == "tailscale_timeout"


def test_other_failure() -> None:
    runner = FakeRunner(CommandResult(1, "something broke"))
    with pytest.raises(TailscaleError) as raised:
        Tailscale(8123, runner=runner, executable=EXE).serve()
    assert raised.value.code == "tailscale_failed"


def test_not_installed_cannot_serve() -> None:
    with pytest.raises(TailscaleError) as raised:
        Tailscale(8123, runner=FakeRunner(), executable=None).serve()
    assert raised.value.code == "tailscale_not_installed"


def test_port_must_be_valid() -> None:
    for port in (0, 70000):
        with pytest.raises(ValueError, match="port"):
            Tailscale(port, runner=FakeRunner(), executable=EXE)


def test_run_command_keeps_output_after_time_limit() -> None:
    import sys

    from minecontrol.services.tailscale import run_command

    script = (
        "import time; print('https://login.tailscale.com/f/serve?node=x', flush=True); "
        "time.sleep(30)"
    )
    result = run_command([sys.executable, "-c", script], 2.0)
    assert result.returncode is None
    assert "login.tailscale.com" in result.output
    done = run_command([sys.executable, "-c", "print('ok')"], 10.0)
    assert done == CommandResult(0, "ok\n")
