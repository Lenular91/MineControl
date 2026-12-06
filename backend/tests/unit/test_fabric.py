from pathlib import Path
from typing import Any

import httpx2
import pytest

from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.fabric import API_URL, FabricCatalog, maven_path
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

LOADER = "0.20.1"

# Shapes copied from real meta.fabricmc.net responses (December 2026), trimmed.
GAME = [
    {"version": "26.4-rc-1", "stable": False},
    {"version": "26.3", "stable": True},
    {"version": "1.18", "stable": True},
    {"version": "1.14 Pre-Release 1", "stable": False},  # spaces: never used
    {"version": "../etc", "stable": True},
]
LOADERS = [
    {
        "separator": ".",
        "build": 2,
        "maven": "net.fabricmc:fabric-loader:0.21.0",
        "version": "0.21.0",
        "stable": False,
    },
    {
        "separator": ".",
        "build": 1,
        "maven": f"net.fabricmc:fabric-loader:{LOADER}",
        "version": LOADER,
        "stable": True,
    },
    {
        "separator": ".",
        "build": 0,
        "maven": "net.fabricmc:fabric-loader:0.20.0",
        "version": "0.20.0",
        "stable": True,
    },
]


def profile(game: str) -> dict[str, Any]:
    return {
        "id": f"fabric-loader-{LOADER}-{game}",
        "inheritsFrom": game,
        "type": "release",
        "mainClass": "net.fabricmc.loader.impl.launch.knot.KnotServer",
        "arguments": {
            "game": [],
            "jvm": [
                "-XX:+UnlockDiagnosticVMOptions",
                "-XX:-UseBASE64Intrinsics",
                "-javaagent:evil.jar",  # never taken
                {"rules": [], "value": "-Dx=y"},
            ],
        },
        "libraries": [
            {
                "name": "org.ow2.asm:asm:9.10.1",
                "url": "https://maven.fabricmc.net/",
                "md5": "9cb72080438acf27f2607002e1444a7b",
                "sha1": "ada2141c0cc52ee8f5c48cd5fa4ce0e794f22236",
                "sha256": "ed825d10ab1399c8c0cb669e688cf0c8c82629b4c8399b58352b68e92ca10fcb",
                "sha512": "8" * 128,
                "size": 126151,
            },
            {
                "name": "net.fabricmc:sponge-mixin:0.17.5+mixin.0.8.7",
                "url": "https://maven.fabricmc.net/",
                "sha1": "b" * 40,
                "size": 1551593,
            },
            {"name": f"net.fabricmc:intermediary:{game}", "url": "https://maven.fabricmc.net/"},
            {"name": f"net.fabricmc:fabric-loader:{LOADER}", "url": "https://maven.fabricmc.net"},
        ],
    }


class Fabric:
    def __init__(self) -> None:
        self.online = True
        self.requests: list[str] = []
        self.documents: dict[str, Any] = {
            f"{API_URL}/game": GAME,
            f"{API_URL}/loader": LOADERS,
            f"{API_URL}/loader/26.3/{LOADER}/server/json": profile("26.3"),
            f"{API_URL}/loader/1.18/{LOADER}/server/json": profile("1.18"),
        }

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(str(request.url))
        if not self.online:
            raise httpx2.ConnectError("offline", request=request)
        document = self.documents.get(str(request.url))
        if document is None:
            return httpx2.Response(404, text="Not Found")
        return httpx2.Response(200, json=document)


@pytest.fixture
def fabric() -> Fabric:
    return Fabric()


@pytest.fixture
def catalog(tmp_path: Path, fabric: Fabric) -> FabricCatalog:
    client = build_http_client(transport=httpx2.MockTransport(fabric))
    return FabricCatalog(RemoteJson(client, JsonCache(tmp_path / "cache")))


def test_supported_versions(catalog: FabricCatalog) -> None:
    assert catalog.versions().ids == {"26.4-rc-1", "26.3", "1.18"}


def test_latest_stable_loader(catalog: FabricCatalog) -> None:
    assert catalog.loader_version() == LOADER


def test_server_profile(catalog: FabricCatalog) -> None:
    server = catalog.server("26.3")

    assert server.loader_version == LOADER
    assert server.main_class == "net.fabricmc.loader.impl.launch.knot.KnotServer"
    assert server.jvm_arguments == ("-XX:+UnlockDiagnosticVMOptions", "-XX:-UseBASE64Intrinsics")
    asm, mixin, intermediary, loader = server.libraries
    assert asm.path == "org/ow2/asm/asm/9.10.1/asm-9.10.1.jar"
    assert asm.url == "https://maven.fabricmc.net/org/ow2/asm/asm/9.10.1/asm-9.10.1.jar"
    assert (asm.algorithm, asm.digest, asm.size) == ("sha512", "8" * 128, 126151)
    assert (mixin.algorithm, mixin.digest) == ("sha1", "b" * 40)
    assert mixin.path.endswith("sponge-mixin-0.17.5+mixin.0.8.7.jar")
    assert intermediary.path == "net/fabricmc/intermediary/26.3/intermediary-26.3.jar"
    assert (intermediary.algorithm, intermediary.digest, intermediary.size) == (None, None, None)
    assert loader.url.startswith("https://maven.fabricmc.net/net/fabricmc/fabric-loader/")


@pytest.mark.parametrize("version_id", ["1.12.2", "../etc", "1.14 Pre-Release 1"])
def test_versions_fabric_does_not_cover(
    catalog: FabricCatalog, fabric: Fabric, version_id: str
) -> None:
    with pytest.raises(NotFoundError) as error:
        catalog.server(version_id)

    assert error.value.code == "fabric_version_not_found"
    assert fabric.requests == [f"{API_URL}/game"]


def test_no_stable_loader(catalog: FabricCatalog, fabric: Fabric) -> None:
    fabric.documents[f"{API_URL}/loader"] = [LOADERS[0]]

    with pytest.raises(UnavailableError) as error:
        catalog.server("26.3")

    assert error.value.code == "fabric_loader_not_available"


@pytest.mark.parametrize(
    "change",
    [
        {"mainClass": "Main; calc.exe"},
        {"libraries": []},
        {"libraries": [{"name": "../../evil:x:1"}]},
        {"libraries": [{"name": "only:two"}]},
    ],
)
def test_unexpected_profiles_are_refused(
    catalog: FabricCatalog, fabric: Fabric, change: dict[str, Any]
) -> None:
    fabric.documents[f"{API_URL}/loader/26.3/{LOADER}/server/json"] = {**profile("26.3"), **change}

    with pytest.raises(UnavailableError):
        catalog.server("26.3")


def test_fabric_offline_with_cache(catalog: FabricCatalog, fabric: Fabric) -> None:
    catalog.versions()
    fabric.online = False

    result = catalog.versions(refresh=True)

    assert "26.3" in result.ids
    assert result.stale


@pytest.mark.parametrize(
    ("name", "path"),
    [
        ("a.b:c:1.0", "a/b/c/1.0/c-1.0.jar"),
        ("a.b:c:1.0:natives", "a/b/c/1.0/c-1.0-natives.jar"),
    ],
)
def test_maven_path(name: str, path: str) -> None:
    assert maven_path(name) == path
