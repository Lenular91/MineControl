import hashlib
import io
import zipfile
from pathlib import Path

import httpx2
import pytest

from minecontrol.db.models import ServerSoftware
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.downloads import ExpectedFile
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    UnavailableError,
)
from minecontrol.services.fabric import FabricCatalog, FabricLibrary
from minecontrol.services.paper import PaperCatalog
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from minecontrol.services.server_files import (
    FABRIC_LAUNCHER_CLASS,
    FABRIC_LAUNCHER_PROPERTIES,
    SERVER_JAR,
    VANILLA_JAR,
    FabricParts,
    ServerJar,
    ServerJarResolver,
    fabric_launcher,
    install_server_jar,
)
from support.fabric import LOADER, Fabric
from support.mojang import Mojang
from support.paper import Paper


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
    fabric = build_http_client(transport=httpx2.MockTransport(Fabric()))
    return ServerJarResolver(
        MojangCatalog(RemoteJson(mojang, JsonCache(tmp_path / "mojang"))),
        PaperCatalog(RemoteJson(paper, JsonCache(tmp_path / "paper"))),
        FabricCatalog(RemoteJson(fabric, JsonCache(tmp_path / "fabric"))),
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
    assert jar.file is not None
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
        (ServerSoftware.FABRIC, "1.6.4", "fabric_version_not_found"),
        (ServerSoftware.FABRIC, "1.18", "server_jar_not_available"),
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


# --------------------------------------------------------------------------- Fabric


def test_fabric_is_mojangs_jar_plus_the_loaders_libraries(resolver: ServerJarResolver) -> None:
    jar = resolver.resolve(ServerSoftware.FABRIC, "26.3")

    assert jar.file is not None
    assert jar.file.url == "https://piston-data.mojang.com/v1/objects/aaaa/server.jar"
    assert jar.fabric is not None
    assert jar.fabric.loader_version == LOADER
    assert jar.fabric.main_class == "net.fabricmc.loader.impl.launch.knot.KnotServer"
    assert len(jar.fabric.libraries) == 4


MAVEN = "https://maven.fabricmc.net/"


def _library(path: str, body: bytes, *, published: bool) -> FabricLibrary:
    digest = hashlib.sha256(body).hexdigest()
    return FabricLibrary(
        name=path,
        path=path,
        url=MAVEN + path,
        algorithm="sha256" if published else None,
        digest=digest if published else None,
        size=len(body) if published else None,
    )


class Maven:
    """Mojang's jar, and Fabric's repository with its .sha512 files."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files
        self.requests: list[str] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        url = str(request.url)
        self.requests.append(f"{request.method} {url}")
        if url.endswith(".sha512"):
            body = self.files[url.removesuffix(".sha512")]
            return httpx2.Response(200, text=f"{hashlib.sha512(body).hexdigest()}  file.jar")
        body = self.files[url]
        if request.method == "HEAD":
            return httpx2.Response(200, headers={"content-length": str(len(body))})
        return httpx2.Response(200, content=body)


def _fabric_setup() -> tuple[ServerJar, Maven]:
    asm, loader = _jar(b"asm"), _jar(b"loader")
    libraries = (
        _library("org/ow2/asm/asm/9.10.1/asm-9.10.1.jar", asm, published=True),
        _library(
            "net/fabricmc/fabric-loader/0.20.1/fabric-loader-0.20.1.jar", loader, published=False
        ),
    )
    jar = ServerJar(
        ServerSoftware.FABRIC,
        "26.3",
        None,
        _server_jar().file,
        FabricParts(LOADER, "net.fabricmc.loader.impl.launch.knot.KnotServer", libraries),
    )
    maven = Maven({JAR_URL: JAR, libraries[0].url: asm, libraries[1].url: loader})
    return jar, maven


def test_fabric_install_checks_every_file_then_writes_its_launcher(tmp_path: Path) -> None:
    jar, maven = _fabric_setup()
    directory = tmp_path / "server"
    progress: list[tuple[int, int]] = []

    install_server_jar(
        build_http_client(transport=httpx2.MockTransport(maven)),
        jar,
        directory,
        progress=lambda done, total: progress.append((done, total)),
    )

    assert (directory / VANILLA_JAR).read_bytes() == JAR
    assert (directory / "libraries/org/ow2/asm/asm/9.10.1/asm-9.10.1.jar").is_file()
    assert (
        directory / "libraries/net/fabricmc/fabric-loader/0.20.1/fabric-loader-0.20.1.jar"
    ).is_file()
    assert (directory / FABRIC_LAUNCHER_PROPERTIES).read_text(encoding="ascii") == (
        f"serverJar={VANILLA_JAR}\n"
    )
    total = progress[-1][1]
    assert progress[-1] == (total, total)
    assert (
        f"GET {MAVEN}net/fabricmc/fabric-loader/0.20.1/fabric-loader-0.20.1.jar.sha512"
        in maven.requests
    )
    assert (
        f"GET {MAVEN}org/ow2/asm/asm/9.10.1/asm-9.10.1.jar.sha512" not in maven.requests
    )  # published
    assert not list(directory.rglob("*.part"))

    with zipfile.ZipFile(directory / SERVER_JAR) as launcher:
        assert sorted(launcher.namelist()) == [
            "META-INF/MANIFEST.MF",
            "fabric-server-launch.properties",
        ]
        manifest = launcher.read("META-INF/MANIFEST.MF").decode("ascii")
        properties = launcher.read("fabric-server-launch.properties").decode("ascii")
    assert all(len(line) <= 72 for line in manifest.split("\r\n"))
    unfolded = manifest.replace("\r\n ", "")
    assert f"Main-Class: {FABRIC_LAUNCHER_CLASS}\r\n" in unfolded
    assert (
        "Class-Path: libraries/org/ow2/asm/asm/9.10.1/asm-9.10.1.jar "
        "libraries/net/fabricmc/fabric-loader/0.20.1/fabric-loader-0.20.1.jar\r\n"
    ) in unfolded
    assert properties == "launch.mainClass=net.fabricmc.loader.impl.launch.knot.KnotServer\n"


def test_a_corrupted_library_leaves_no_launcher(tmp_path: Path) -> None:
    jar, maven = _fabric_setup()
    assert jar.fabric is not None
    maven.files[jar.fabric.libraries[0].url] = _jar(b"tampered")
    directory = tmp_path / "server"

    with pytest.raises(UnavailableError):
        install_server_jar(build_http_client(transport=httpx2.MockTransport(maven)), jar, directory)

    assert not (directory / SERVER_JAR).exists()
    assert not list(directory.rglob("*.part"))


def test_libraries_only_come_from_fabrics_repository(tmp_path: Path) -> None:
    jar, maven = _fabric_setup()
    assert jar.fabric is not None
    evil = FabricLibrary("x", "x/x.jar", "https://evil.example/x/x.jar", None, None, None)
    jar = ServerJar(
        jar.software,
        jar.minecraft_version,
        None,
        jar.file,
        FabricParts(LOADER, jar.fabric.main_class, (evil,)),
    )

    with pytest.raises(UnavailableError):
        install_server_jar(build_http_client(transport=httpx2.MockTransport(maven)), jar, tmp_path)

    assert maven.requests == []


def test_launcher_manifest_lines_are_cut_at_72_bytes() -> None:
    long = tuple(
        FabricLibrary(
            f"l{i}", f"group/very/long/name/{i}/artifact-{i}.jar", MAVEN, None, None, None
        )
        for i in range(20)
    )
    launcher = fabric_launcher(FabricParts(LOADER, "a.B", long))

    with zipfile.ZipFile(io.BytesIO(launcher)) as jar:
        manifest = jar.read("META-INF/MANIFEST.MF").decode("ascii")
    lines = manifest.split("\r\n")
    assert max(len(line) for line in lines) == 72
    assert manifest.endswith("\r\n\r\n")
    assert manifest.replace("\r\n ", "").count("group/very/long/name/") == 20
