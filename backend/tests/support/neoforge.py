"""NeoForge's list of versions without the network, its installer and its mods."""

from pathlib import Path
from typing import Any

import httpx2

from minecontrol.services.neoforge import API_URL
from minecontrol.services.neoforge_install import args_file, installer_url

# Shapes copied from the real maven.neoforged.net list (December 2026), trimmed.
VERSIONS = [
    "0.25w14craftmine.3-beta",  # April Fools: ignored
    "21.1.199",
    "21.1.200",
    "21.1.9",
    "21.0.167",
    "21.0.168-beta",
    "21.6.20-beta",  # betas only
    "26.1.0.0-alpha.1+snapshot-1",  # snapshot build: ignored
    "26.3.0.118",
    "26.3.0.119-beta",
    "26.3.0.99",
    "26.1.1.5-beta",
    "1.2.3",  # no Minecraft version: ignored
]


class NeoForge:
    def __init__(self) -> None:
        self.online = True
        self.requests: list[str] = []
        self.document: object = {"isSnapshot": False, "versions": VERSIONS}

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(str(request.url))
        if not self.online:
            raise httpx2.ConnectError("offline", request=request)
        if str(request.url) != API_URL:
            return httpx2.Response(404, text="Not Found")
        return httpx2.Response(200, json=self.document)


VERSION = "26.3.0.118"
INSTALLER = b"PK\x03\x04 neoforge installer"
URL = installer_url(VERSION)


class FakeInstaller:
    """Stands for ``java -jar installer --installServer``: writes what NeoForge's does
    (or Forge's: ``launch``, the file the server starts from)."""

    def __init__(
        self,
        *,
        code: int = 0,
        writes_args: bool = True,
        runs_for: int = 1,
        launch: str | None = None,
    ) -> None:
        self.code = code
        self.writes_args = writes_args
        self.launch = launch
        self.runs_for = runs_for  # polls before it exits
        self.calls: list[tuple[list[str], dict[str, Any]]] = []
        self.killed = False
        self.installer_bytes: bytes | None = None

    def __call__(self, command: list[str], **options: Any) -> Any:
        self.calls.append((command, options))
        installer = Path(command[2])
        self.installer_bytes = installer.read_bytes()
        directory = Path(command[4])
        (directory / f"{installer.name}.log").write_text("Checksum validated.\n", encoding="utf-8")
        if self.writes_args:
            args = directory / (self.launch or args_file(VERSION))
            args.parent.mkdir(parents=True, exist_ok=True)
            args.write_text("-classpath x\nnet.neoforged.fml.startup.Server\n", encoding="utf-8")
        return self

    # subprocess.Popen's surface used by run_installer
    returncode: int | None = None

    def poll(self) -> int | None:
        if self.killed:
            return self.returncode
        self.runs_for -= 1
        if self.runs_for > 0:
            return None
        self.returncode = self.code
        return self.code

    def kill(self) -> None:
        self.killed = True
        self.returncode = -9

    def wait(self) -> int | None:
        return self.returncode


MANIFEST = "Manifest-Version: 1.0\r\nImplementation-Version: 19.21.0.247\r\n"


def _toml(mod_id: str, *dependencies: tuple[str, str]) -> str:
    text = f'[[mods]]\nmodId = "{mod_id}"\nversion = "1.0"\n'
    for dependency, kind in dependencies:
        text += f'[[dependencies.{mod_id}]]\nmodId = "{dependency}"\n{kind}\n'
    return text
