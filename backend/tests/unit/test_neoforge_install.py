import hashlib
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest

from minecontrol.services.downloads import DownloadCancelledError
from minecontrol.services.errors import RuleViolationError, UnavailableError
from minecontrol.services.neoforge_install import (
    INSTALLERS_DIR,
    args_file,
    install_neoforge,
    installer_environment,
    installer_log,
    installer_url,
)
from minecontrol.services.remote import build_http_client

VERSION = "26.3.0.118"
INSTALLER = b"PK\x03\x04 neoforge installer"
URL = installer_url(VERSION)


class Maven:
    """NeoForge's Maven: the installer and the sha512 published next to it."""

    def __init__(self) -> None:
        self.body = INSTALLER
        self.digest = hashlib.sha512(INSTALLER).hexdigest()
        self.redirect: str | None = None

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        url = str(request.url)
        if self.redirect and url == URL:
            return httpx2.Response(302, headers={"location": self.redirect})
        if url == f"{URL}.sha512":
            return httpx2.Response(200, text=self.digest)
        if url == URL:
            headers = {"content-length": str(len(self.body))}
            body = b"" if request.method == "HEAD" else self.body
            return httpx2.Response(200, headers=headers, content=body)
        return httpx2.Response(404)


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


@pytest.fixture
def maven() -> Maven:
    return Maven()


@pytest.fixture
def client(maven: Maven) -> httpx2.Client:
    return build_http_client(transport=httpx2.MockTransport(maven))


def _install(
    client: httpx2.Client,
    tmp_path: Path,
    installer: Callable[..., Any],
    **options: Any,
) -> Path:
    directory = tmp_path / "server"
    install_neoforge(
        client,
        VERSION,
        directory,
        tmp_path / "java" / "bin" / "java.exe",
        tmp_path / "cache",
        disk_free=lambda _path: 10 * 1024**3,
        popen=installer,
        **options,
    )
    return directory


def test_runs_the_verified_installer_into_the_server_folder(
    client: httpx2.Client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JAVA_TOOL_OPTIONS", "-javaagent:evil.jar")
    installer = FakeInstaller()
    phases: list[str] = []

    directory = _install(client, tmp_path, installer, installing=lambda: phases.append("run"))

    [(command, options)] = installer.calls
    java, jar_flag, jar, install_flag, target = command
    assert (java, jar_flag, install_flag) == (
        str(tmp_path / "java" / "bin" / "java.exe"),
        "-jar",
        "--installServer",
    )
    assert Path(target) == directory
    assert Path(jar).parent == tmp_path / "cache" / INSTALLERS_DIR
    assert installer.installer_bytes == INSTALLER  # the checked bytes are the ones run
    assert options["cwd"] == directory
    assert options["stdin"] == subprocess.DEVNULL
    assert "shell" not in options
    assert "JAVA_TOOL_OPTIONS" not in options["env"]
    assert phases == ["run"]
    assert (directory / args_file(VERSION)).is_file()
    assert (directory / installer_log(VERSION)).is_file()  # kept, renamed
    assert list((tmp_path / "cache" / INSTALLERS_DIR).iterdir()) == []  # installer removed


def test_a_corrupt_installer_is_never_run(
    client: httpx2.Client, maven: Maven, tmp_path: Path
) -> None:
    maven.body = b"PK\x03\x04 tampered installer!"  # same size, other bytes
    maven.body = maven.body[: len(INSTALLER)]
    installer = FakeInstaller()

    with pytest.raises(UnavailableError) as error:
        _install(client, tmp_path, installer)

    assert error.value.code == "checksum_mismatch"
    assert installer.calls == []
    assert list((tmp_path / "cache" / INSTALLERS_DIR).iterdir()) == []


def test_an_installer_served_elsewhere_is_refused(
    client: httpx2.Client, maven: Maven, tmp_path: Path
) -> None:
    maven.redirect = "https://example.com/neoforge-installer.jar"
    installer = FakeInstaller()

    with pytest.raises(UnavailableError):
        _install(client, tmp_path, installer)

    assert installer.calls == []


def test_a_failed_installer_fails_the_installation(client: httpx2.Client, tmp_path: Path) -> None:
    with pytest.raises(UnavailableError) as error:
        _install(client, tmp_path, FakeInstaller(code=1, writes_args=False))

    assert error.value.code == "neoforge_install_failed"
    assert installer_log(VERSION) in error.value.message


def test_success_is_checked_on_disk(client: httpx2.Client, tmp_path: Path) -> None:
    with pytest.raises(UnavailableError) as error:
        _install(client, tmp_path, FakeInstaller(writes_args=False))

    assert error.value.code == "neoforge_install_failed"


def test_cancel_stops_the_installer(client: httpx2.Client, tmp_path: Path) -> None:
    installer = FakeInstaller(runs_for=1000)
    cancel = threading.Event()

    with pytest.raises(DownloadCancelledError):  # cancelled once the installer runs
        _install(client, tmp_path, installer, cancel=cancel, installing=cancel.set)

    assert installer.killed


def test_not_enough_space(client: httpx2.Client, tmp_path: Path) -> None:
    installer = FakeInstaller()

    with pytest.raises(RuleViolationError) as error:
        install_neoforge(
            client,
            VERSION,
            tmp_path / "server",
            tmp_path / "java.exe",
            tmp_path / "cache",
            disk_free=lambda _path: 10,
            popen=installer,
        )

    assert error.value.code == "not_enough_space"
    assert installer.calls == []


@pytest.mark.parametrize("version", ["../../evil", "26.3.0.118; calc", "1.2.3"])
def test_only_neoforge_build_numbers(version: str) -> None:
    with pytest.raises(UnavailableError):
        installer_url(version)


def test_environment_without_java_options() -> None:
    environment = installer_environment(
        {"PATH": "x", "java_tool_options": "-javaagent:a", "_JAVA_OPTIONS": "b", "TEMP": "t"}
    )

    assert environment == {"PATH": "x", "TEMP": "t"}
