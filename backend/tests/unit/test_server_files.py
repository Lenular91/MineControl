import hashlib
import io
import zipfile
from pathlib import Path

import httpx2
import pytest
from test_catalog import Mojang
from test_paper import Paper

from minecontrol.db.models import ServerSoftware
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.downloads import ExpectedFile
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    UnavailableError,
)
from minecontrol.services.paper import PaperCatalog
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from minecontrol.services.server_files import (
    SERVER_JAR,
    ServerJar,
    ServerJarResolver,
    install_server_jar,
)


def _jar(content: bytes = b"class") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        bundle.writestr("net/minecraft/Main.class", content)
    return buffer.getvalue()


JAR = _jar()
JAR_URL = "https://piston-data.mojang.com/v1/objects/abc/server.jar"


def _server_jar(body: bytes = JAR, url: str = JAR_URL) -> ServerJar:
    sha1 = hashlib.sha1(body, usedforsecurity=False).hexdigest()
    return ServerJar(
        software=ServerSoftware.VANILLA,
        minecraft_version="26.3",
        build=None,
        file=ExpectedFile(url, len(body), "sha1", sha1),
    )


class Cdn:
    def __init__(self, body: bytes = JAR) -> None:
        self.body = body
        self.requests: list[str] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(str(request.url))
        return httpx2.Response(200, content=self.body)


def _client(cdn: Cdn) -> httpx2.Client:
    return build_http_client(transport=httpx2.MockTransport(cdn))


# --------------------------------------------------------------------------- resolve


@pytest.fixture
def resolver(tmp_path: Path) -> ServerJarResolver:
    mojang = build_http_client(transport=httpx2.MockTransport(Mojang()))
    paper = build_http_client(transport=httpx2.MockTransport(Paper()))
    return ServerJarResolver(
        MojangCatalog(RemoteJson(mojang, JsonCache(tmp_path / "mojang"))),
        PaperCatalog(RemoteJson(paper, JsonCache(tmp_path / "paper"))),
    )


def test_vanilla_jar_comes_from_mojang_with_its_sha1(resolver: ServerJarResolver) -> None:
    jar = resolver.resolve(ServerSoftware.VANILLA, "26.3")

    assert jar.build is None
    assert jar.file == ExpectedFile(
        "https://piston-data.mojang.com/v1/objects/aaaa/server.jar", 62294556, "sha1", "a" * 40
    )


def test_paper_jar_is_the_latest_stable_build(resolver: ServerJarResolver) -> None:
    jar = resolver.resolve(ServerSoftware.PAPER, "26.3")

    assert jar.build == 271
    assert jar.file.algorithm == "sha256"
    assert jar.file.digest == f"{271:064x}"
    assert jar.file.url.startswith("https://fill-data.papermc.io/")


@pytest.mark.parametrize(
    ("software", "version_id", "code"),
    [
        (ServerSoftware.VANILLA, "1.18", "server_jar_not_available"),
        (ServerSoftware.VANILLA, "nope", "version_not_found"),
        (ServerSoftware.PAPER, "26.3-rc-3", "paper_build_not_available"),
        (ServerSoftware.PAPER, "1.6.4", "paper_version_not_found"),
    ],
)
def test_versions_without_a_jar(
    resolver: ServerJarResolver, software: ServerSoftware, version_id: str, code: str
) -> None:
    with pytest.raises(NotFoundError) as error:
        resolver.resolve(software, version_id)

    assert error.value.code == code


# --------------------------------------------------------------------------- install


def test_install_puts_a_verified_server_jar_in_place(tmp_path: Path) -> None:
    cdn = Cdn()
    progress: list[int] = []

    path = install_server_jar(
        _client(cdn),
        _server_jar(),
        tmp_path / "server",
        progress=lambda done, total: progress.append(done),
    )

    assert path == tmp_path / "server" / SERVER_JAR
    assert path.read_bytes() == JAR
    assert progress[-1] == len(JAR)
    assert [child.name for child in path.parent.iterdir()] == [SERVER_JAR]


def test_reinstall_replaces_the_jar(tmp_path: Path) -> None:
    directory = tmp_path / "server"
    install_server_jar(_client(Cdn()), _server_jar(), directory)
    newer = _jar(b"newer")

    install_server_jar(_client(Cdn(newer)), _server_jar(newer), directory)

    assert (directory / SERVER_JAR).read_bytes() == newer


def test_a_corrupted_download_keeps_the_previous_jar(tmp_path: Path) -> None:
    directory = tmp_path / "server"
    install_server_jar(_client(Cdn()), _server_jar(), directory)

    with pytest.raises(UnavailableError) as error:
        install_server_jar(_client(Cdn(_jar(b"evil"))), _server_jar(), directory)

    assert error.value.code == "checksum_mismatch"
    assert [child.name for child in directory.iterdir()] == [SERVER_JAR]
    assert (directory / SERVER_JAR).read_bytes() == JAR


def test_a_file_that_is_not_a_jar_is_refused(tmp_path: Path) -> None:
    body = b"<html>not a jar</html>"

    with pytest.raises(UnavailableError) as error:
        install_server_jar(_client(Cdn(body)), _server_jar(body), tmp_path / "server")

    assert error.value.code == "package_invalid"
    assert list((tmp_path / "server").iterdir()) == []


def test_jars_only_come_from_mojang_and_paper(tmp_path: Path) -> None:
    cdn = Cdn()

    with pytest.raises(UnavailableError):
        install_server_jar(
            _client(cdn), _server_jar(url="https://example.com/server.jar"), tmp_path / "server"
        )

    assert cdn.requests == []


def test_not_enough_space(tmp_path: Path) -> None:
    with pytest.raises(RuleViolationError) as error:
        install_server_jar(
            _client(Cdn()), _server_jar(), tmp_path / "server", disk_free=lambda path: len(JAR)
        )

    assert error.value.code == "not_enough_space"


def test_a_locked_jar_means_the_server_is_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def locked(source: Path, target: Path, *, replace: bool = False) -> None:
        raise PermissionError(32, "used by another process")

    monkeypatch.setattr("minecontrol.services.server_files.rename_with_retry", locked)

    with pytest.raises(ConflictError) as error:
        install_server_jar(_client(Cdn()), _server_jar(), tmp_path / "server")

    assert error.value.code == "server_files_in_use"
    assert list((tmp_path / "server").iterdir()) == []
