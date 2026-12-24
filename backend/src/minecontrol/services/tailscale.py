"""Tailscale Serve, driven by MineControl for remote access (ADR 0031).

Tailscale receives the connections of the user's own devices, over HTTPS on
their private network, and forwards them to ``http://127.0.0.1:<port>``:
MineControl itself never listens on the network.

Commands are fixed argument lists, never built from what a page sends; the
only parameter is MineControl's own port, an integer. Each has a time limit:
``tailscale serve`` waits forever when HTTPS is not yet allowed on the
tailnet, printing the link that allows it.
"""

import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from minecontrol.core.system import NO_WINDOW
from minecontrol.services.errors import ServiceError

COMMAND_TIMEOUT_SECONDS = 20.0
HTTPS_PORT = "443"
_CONSENT_URL = re.compile(r"https://login\.tailscale\.com/\S+")


class TailscaleState(StrEnum):
    NOT_INSTALLED = "not_installed"
    STOPPED = "stopped"  # installed, but its service is not running
    LOGGED_OUT = "logged_out"
    RUNNING = "running"


@dataclass(frozen=True)
class TailscaleStatus:
    state: TailscaleState
    dns_name: str | None  # pc.tailnet.ts.net, without the trailing dot
    serving: bool  # Tailscale Serve forwards HTTPS to this MineControl


@dataclass(frozen=True)
class CommandResult:
    returncode: int | None  # None: stopped after the time limit
    output: str  # stdout and stderr together


class TailscaleError(ServiceError):
    def __init__(self, code: str, message: str, consent_url: str | None = None) -> None:
        super().__init__(code, message)
        self.consent_url = consent_url


Runner = Callable[[list[str], float], CommandResult]


def run_command(argv: list[str], timeout: float) -> CommandResult:
    """Run a fixed command without a console window; keep its output on timeout."""
    process = subprocess.Popen(  # noqa: S603 - fixed argument list, no shell
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=NO_WINDOW,
    )
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        output, _ = process.communicate()
        return CommandResult(None, output or "")
    return CommandResult(process.returncode, output or "")


def find_tailscale() -> Path | None:
    found = shutil.which("tailscale")
    if found:
        return Path(found)
    for base in (os.environ.get("PROGRAMFILES"), r"C:\Program Files"):
        if base:
            candidate = Path(base) / "Tailscale" / "tailscale.exe"
            if candidate.is_file():
                return candidate
    return None


class Tailscale:
    def __init__(
        self, port: int, runner: Runner = run_command, executable: Path | None = None
    ) -> None:
        if not 1 <= port <= 65535:
            raise ValueError(f"invalid port: {port}")
        self.target = f"http://127.0.0.1:{port}"
        self.runner = runner
        self.executable = executable

    def _run(self, *args: str) -> CommandResult:
        if self.executable is None:
            raise TailscaleError(
                "tailscale_not_installed", "Tailscale n'est pas installé sur ce PC."
            )
        return self.runner([str(self.executable), *args], COMMAND_TIMEOUT_SECONDS)

    def status(self) -> TailscaleStatus:
        if self.executable is None:
            return TailscaleStatus(TailscaleState.NOT_INSTALLED, None, False)
        result = self._run("status", "--json")
        data = _json(result.output) if result.returncode == 0 else None
        if data is None:
            return TailscaleStatus(TailscaleState.STOPPED, None, False)
        if data.get("BackendState") != "Running":
            state = (
                TailscaleState.STOPPED
                if data.get("BackendState") == "Stopped"
                else TailscaleState.LOGGED_OUT
            )
            return TailscaleStatus(state, None, False)
        self_node = data.get("Self")
        dns = self_node.get("DNSName") if isinstance(self_node, dict) else None
        dns_name = dns.rstrip(".") if isinstance(dns, str) and dns.strip(".") else None
        return TailscaleStatus(TailscaleState.RUNNING, dns_name, self._serving())

    def _serving(self) -> bool:
        result = self._run("serve", "status", "--json")
        config = _json(result.output) if result.returncode == 0 else None
        web = config.get("Web") if config else None
        if not isinstance(web, dict):
            return False
        for host_port, site in web.items():
            if not str(host_port).endswith(f":{HTTPS_PORT}") or not isinstance(site, dict):
                continue
            handlers = site.get("Handlers")
            root = handlers.get("/") if isinstance(handlers, dict) else None
            if isinstance(root, dict) and str(root.get("Proxy", "")).rstrip("/") == self.target:
                return True
        return False

    def serve(self) -> None:
        """Forward https://<this PC>.ts.net to MineControl, in the background."""
        result = self._run("serve", "--bg", f"--https={HTTPS_PORT}", self.target)
        if result.returncode == 0:
            return
        consent = _CONSENT_URL.search(result.output)
        if consent:
            raise TailscaleError(
                "tailscale_https_disabled",
                "Autorisez d'abord HTTPS sur votre réseau Tailscale, puis réessayez.",
                consent_url=consent.group(0),
            )
        if result.returncode is None:
            raise TailscaleError("tailscale_timeout", "Tailscale ne répond pas. Réessayez.")
        raise _refused(result)

    def stop_serving(self) -> None:
        result = self._run("serve", f"--https={HTTPS_PORT}", "off")
        if result.returncode != 0:
            raise _refused(result)


def _refused(result: CommandResult) -> TailscaleError:
    if "--operator" in result.output:  # Linux: only root may change it by default
        return TailscaleError(
            "tailscale_operator",
            "Tailscale n'autorise pas encore MineControl. Sur la machine, lancez : "
            "sudo tailscale set --operator=minecontrol",
        )
    return TailscaleError("tailscale_failed", f"Tailscale a refusé : {result.output.strip()[:300]}")


def _json(text: str) -> dict[str, Any] | None:
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None
