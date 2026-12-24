import hashlib
from pathlib import Path

import httpx2
import pytest
from test_neoforge_install import INSTALLER, FakeInstaller

from minecontrol.core.system import LOADER_ARGS_FILE
from minecontrol.services.errors import UnavailableError
from minecontrol.services.forge_install import (
    install_forge,
    installer_log,
    installer_url,
    launch_file,
    maven_version,
)
from minecontrol.services.loader_install import INSTALLERS_DIR
from minecontrol.services.remote import build_http_client

MINECRAFT = "1.20.1"
BUILD = "47.4.28"
URL = installer_url(MINECRAFT, BUILD)


class Maven:
    """Forge's Maven: the installer and the sha512 published next to it."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {
            URL: INSTALLER,
            f"{URL}.sha512": hashlib.sha512(INSTALLER).hexdigest().encode(),
        }

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        body = self.files.get(str(request.url))
        if body is None:
            return httpx2.Response(404)
        headers = {"content-length": str(len(body))}
        return httpx2.Response(
            200, headers=headers, content=b"" if request.method == "HEAD" else body
        )


@pytest.fixture
def maven() -> Maven:
    return Maven()


@pytest.fixture
def client(maven: Maven) -> httpx2.Client:
    return build_http_client(transport=httpx2.MockTransport(maven))


def test_forge_names_its_builds_after_minecraft() -> None:
    assert maven_version("1.20.1", "47.4.28") == "1.20.1-47.4.28"
    assert URL == (
        "https://maven.minecraftforge.net/net/minecraftforge/forge/"
        "1.20.1-47.4.28/forge-1.20.1-47.4.28-installer.jar"
    )
    assert installer_log("1.20.1", "47.4.28") == "forge-1.20.1-47.4.28-installer.jar.log"


@pytest.mark.parametrize(
    ("minecraft", "build", "launch"),
    [
        # As the real installers wrote them (December 2026).
        (
            "1.20.1",
            "47.4.28",
            f"libraries/net/minecraftforge/forge/1.20.1-47.4.28/{LOADER_ARGS_FILE}",
        ),
        ("26.3", "66.1.9", f"libraries/net/minecraftforge/forge/26.3-66.1.9/{LOADER_ARGS_FILE}"),
        (
            "1.17.1",
            "37.1.1",
            f"libraries/net/minecraftforge/forge/1.17.1-37.1.1/{LOADER_ARGS_FILE}",
        ),
        ("1.16.5", "36.2.34", "forge-1.16.5-36.2.34.jar"),
        ("1.13.2", "25.0.223", "forge-1.13.2-25.0.223.jar"),
    ],
)
def test_what_the_server_starts_from(minecraft: str, build: str, launch: str) -> None:
    assert launch_file(minecraft, build) == launch


@pytest.mark.parametrize(
    ("minecraft", "build"),
    [
        ("1.12.2", "14.23.5.2859"),  # before 1.13: not installed by MineControl
        ("../../evil", "47.4.28"),
        ("1.20.1", "47.4.28; calc"),
        ("1.20.1", "../47"),
    ],
)
def test_only_forge_builds_from_1_13_on(minecraft: str, build: str) -> None:
    with pytest.raises(UnavailableError):
        installer_url(minecraft, build)


def _install(client: httpx2.Client, tmp_path: Path, installer: FakeInstaller) -> Path:
    directory = tmp_path / "server"
    install_forge(
        client,
        MINECRAFT,
        BUILD,
        directory,
        tmp_path / "java" / "bin" / "java.exe",
        tmp_path / "cache",
        disk_free=lambda _path: 10 * 1024**3,
        popen=installer,
    )
    return directory


def test_runs_the_verified_installer(client: httpx2.Client, tmp_path: Path) -> None:
    installer = FakeInstaller(launch=launch_file(MINECRAFT, BUILD))

    directory = _install(client, tmp_path, installer)

    [(command, _options)] = installer.calls
    assert command[1:4:2] == ["-jar", "--installServer"]
    assert installer.installer_bytes == INSTALLER
    assert (directory / launch_file(MINECRAFT, BUILD)).is_file()
    assert (directory / installer_log(MINECRAFT, BUILD)).is_file()
    assert list((tmp_path / "cache" / INSTALLERS_DIR).iterdir()) == []


def test_success_is_checked_on_disk(client: httpx2.Client, tmp_path: Path) -> None:
    with pytest.raises(UnavailableError) as error:
        _install(client, tmp_path, FakeInstaller(writes_args=False))

    assert error.value.code == "forge_install_failed"
    assert installer_log(MINECRAFT, BUILD) in error.value.message


def test_a_missing_installer(client: httpx2.Client, maven: Maven, tmp_path: Path) -> None:
    maven.files.clear()
    installer = FakeInstaller()

    with pytest.raises(UnavailableError) as error:
        _install(client, tmp_path, installer)

    assert error.value.code == "forge_installer_not_found"
    assert installer.calls == []


def test_a_corrupt_installer_is_never_run(
    client: httpx2.Client, maven: Maven, tmp_path: Path
) -> None:
    maven.files[URL] = b"x" * len(INSTALLER)
    installer = FakeInstaller()

    with pytest.raises(UnavailableError) as error:
        _install(client, tmp_path, installer)

    assert error.value.code == "checksum_mismatch"
    assert installer.calls == []
