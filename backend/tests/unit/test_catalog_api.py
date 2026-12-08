from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_catalog import Mojang
from test_fabric import Fabric
from test_forge import Forge
from test_java_selection import install_fake_runtime
from test_neoforge import NeoForge
from test_paper import Paper, _build

from minecontrol.services.paper import API_URL
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client


class Sources:
    """Mojang, Paper, Fabric, NeoForge and Forge behind one fake transport."""

    def __init__(self) -> None:
        self.mojang = Mojang()
        self.paper = Paper()
        self.fabric = Fabric()
        self.neoforge = NeoForge()
        self.neoforge.document = {"versions": ["26.3.0.118", "26.3.0.119-beta", "21.1.200"]}
        self.forge = Forge()
        self.forge.document = {
            "promos": {
                "26.3-recommended": "66.1.9",
                "26.3-latest": "66.1.10",
                "1.18-latest": "38.0.17",
                "1.8-recommended": "11.14.4.1563",
            }
        }
        # The Paper fake lists versions that also exist in the Mojang fake.
        self.paper.documents[API_URL] = {"versions": {"26.3": ["26.3"], "1.18": ["1.18"]}}
        self.paper.documents[f"{API_URL}/versions/1.18"] = {
            "version": {
                "id": "1.18",
                "support": {"status": "UNSUPPORTED"},
                "java": {"version": {"minimum": 17}},
            }
        }
        self.paper.documents[f"{API_URL}/versions/1.18/builds"] = [_build(5, "BETA")]

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "api.adoptium.net":
            return httpx2.Response(
                200, json={"available_lts_releases": [8, 11, 17, 21, 25], "most_recent_lts": 25}
            )
        if request.url.host == "fill.papermc.io":
            return self.paper(request)
        if request.url.host == "meta.fabricmc.net":
            return self.fabric(request)
        if request.url.host == "maven.neoforged.net":
            return self.neoforge(request)
        if request.url.host == "files.minecraftforge.net":
            return self.forge(request)
        return self.mojang(request)


@pytest.fixture
def sources(client: TestClient, tmp_path: Path) -> Sources:
    sources = Sources()
    http = build_http_client(transport=httpx2.MockTransport(sources))
    client.app.state.remote = RemoteJson(http, JsonCache(tmp_path / "catalog-cache"))  # type: ignore[attr-defined]
    return sources


# --------------------------------------------------------------------------- list


def test_list_versions(client: TestClient, sources: Sources) -> None:
    response = client.get("/api/v1/catalog/versions")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 14
    assert (body["latest_release"], body["latest_snapshot"]) == ("26.3", "26.4-rc-1")
    assert body["mojang"]["available"] and not body["mojang"]["stale"]
    assert body["paper"]["available"]
    assert body["fabric"]["available"]
    assert body["neoforge"]["available"]
    assert body["forge"]["available"]
    first = body["versions"][0]
    assert first == {
        "id": "26.4-rc-1",
        "channel": "snapshot",
        "released_at": "2026-12-03T12:29:10Z",
        "historical": False,
        "log4shell": False,
        "paper": False,
        "fabric": True,
        "neoforge": False,
        "forge": False,
    }
    paper = {version["id"] for version in body["versions"] if version["paper"]}
    assert paper == {"26.3", "1.18"}
    fabric = {version["id"] for version in body["versions"] if version["fabric"]}
    assert fabric == {"26.4-rc-1", "26.3", "1.18"}
    neoforge = {version["id"] for version in body["versions"] if version["neoforge"]}
    assert neoforge == {"26.3"}  # 1.21.1 is not in the Mojang fake
    forge = {version["id"] for version in body["versions"] if version["forge"]}
    assert forge == {"26.3", "1.18"}  # 1.8: Forge covers it, MineControl does not


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"channel": "release"}, ["26.3", "1.18.1", "1.18", "1.8", "1.6.4", "1.2.5"]),
        ({"channel": "release", "historical": False}, ["26.3", "1.18.1", "1.18", "1.8"]),
        ({"paper_only": True}, ["26.3", "1.18"]),
        ({"fabric_only": True, "channel": "release"}, ["26.3", "1.18"]),
        ({"search": " 1.18 "}, ["1.18.1", "1.18.1-rc3", "1.18"]),
        ({"search": "shareware"}, ["3D Shareware v1.34"]),
    ],
)
def test_list_filters(
    client: TestClient, sources: Sources, params: dict[str, str | bool], expected: list[str]
) -> None:
    body = client.get("/api/v1/catalog/versions", params=params).json()

    assert [version["id"] for version in body["versions"]] == expected


def test_paper_down_keeps_the_mojang_catalogue(client: TestClient, sources: Sources) -> None:
    sources.paper.online = False

    body = client.get("/api/v1/catalog/versions").json()

    assert body["paper"] == {"available": False, "fetched_at": None, "stale": False}
    assert {version["paper"] for version in body["versions"]} == {None}
    assert body["total"] == 14


def test_offline_refresh_serves_stale_data(client: TestClient, sources: Sources) -> None:
    client.get("/api/v1/catalog/versions")
    sources.mojang.online = False
    sources.paper.online = False

    body = client.get("/api/v1/catalog/versions", params={"refresh": True}).json()

    assert body["mojang"]["stale"] and body["paper"]["stale"]
    assert body["total"] == 14


def test_mojang_unreachable_without_cache(client: TestClient, sources: Sources) -> None:
    sources.mojang.online = False

    response = client.get("/api/v1/catalog/versions")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "source_unreachable"


@pytest.mark.parametrize(
    "params", [{"channel": "old_beta"}, {"search": "x" * 65}, {"refresh": "maybe"}]
)
def test_list_query_is_validated(
    client: TestClient, sources: Sources, params: dict[str, str]
) -> None:
    response = client.get("/api/v1/catalog/versions", params=params)

    assert response.status_code == 422


# --------------------------------------------------------------------------- detail


def test_version_with_paper_build(client: TestClient, sources: Sources) -> None:
    body = client.get("/api/v1/catalog/versions/26.3").json()

    assert body["java_major"] == 25
    assert body["vanilla"] == {"available": True, "sha1": "a" * 40, "size": 62294556}
    assert body["paper"]["availability"] == "available"
    assert body["paper"]["support"] == "supported"
    assert body["paper"]["build"]["number"] == 271
    assert body["fabric"] == {
        "availability": "available",
        "loader_version": "0.20.1",
        "libraries": 4,
    }
    assert body["neoforge"] == {
        "availability": "available",
        "version": "26.3.0.118",
        "latest_beta": "26.3.0.119-beta",
        "builds": 2,
    }
    assert body["warnings"] == []


def test_vulnerable_version_with_experimental_paper_only(
    client: TestClient, sources: Sources
) -> None:
    body = client.get("/api/v1/catalog/versions/1.18").json()

    assert body["warnings"] == ["log4shell"]
    assert body["vanilla"]["available"] is False
    assert body["paper"] == {
        "availability": "experimental_only",
        "support": "unsupported",
        "java_minimum": 17,
        "build": None,
        "experimental_builds": 1,
    }


def test_version_ids_with_spaces(client: TestClient, sources: Sources) -> None:
    body = client.get("/api/v1/catalog/versions/3D Shareware v1.34").json()

    assert body["warnings"] == ["log4shell", "snapshot"]
    assert body["paper"]["availability"] == "unavailable"


def test_historical_version(client: TestClient, sources: Sources) -> None:
    body = client.get("/api/v1/catalog/versions/1.2.5").json()

    assert body["warnings"] == ["historical"]
    assert body["java_major"] == 8
    assert body["fabric"]["availability"] == "unavailable"
    assert body["neoforge"] == {
        "availability": "unavailable",
        "version": None,
        "latest_beta": None,
        "builds": 0,
    }


def test_paper_down_on_detail(client: TestClient, sources: Sources) -> None:
    sources.paper.online = False

    body = client.get("/api/v1/catalog/versions/26.3").json()

    assert body["paper"]["availability"] == "unknown"
    assert body["version"]["paper"] is None


@pytest.mark.parametrize("version_id", ["1.2.4", "b1.7.3", "nope"])
def test_unknown_versions(client: TestClient, sources: Sources, version_id: str) -> None:
    response = client.get(f"/api/v1/catalog/versions/{version_id}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "version_not_found"


@pytest.mark.parametrize("version_id", ["..%2F..%2Fx", "-rf", "x" * 65, "a%00b"])
def test_version_id_is_validated(client: TestClient, sources: Sources, version_id: str) -> None:
    response = client.get(f"/api/v1/catalog/versions/{version_id}")

    assert response.status_code in (404, 422)
    assert sources.mojang.requests == []


def test_paper_listed_without_any_build(client: TestClient, sources: Sources) -> None:
    sources.paper.documents[f"{API_URL}/versions/1.18/builds"] = []

    body = client.get("/api/v1/catalog/versions/1.18").json()

    assert body["paper"]["availability"] == "unavailable"


# --------------------------------------------------------------------------- Java


def test_java_requirement_not_installed(client: TestClient, sources: Sources) -> None:
    body = client.get("/api/v1/catalog/versions/26.3").json()

    assert body["java"] == {"required": 25, "recommended": 25, "runtime_id": None}
    assert body["paper_java"] == {"required": 25, "recommended": 25, "runtime_id": None}


def test_java_requirement_with_an_installed_runtime(client: TestClient, sources: Sources) -> None:
    runtimes = client.app.state.runtimes.directory  # type: ignore[attr-defined]
    install_fake_runtime(runtimes, "temurin-jdk8u514-b01-x64", 8)

    body = client.get("/api/v1/catalog/versions/1.2.5").json()

    assert body["java"] == {
        "required": 8,
        "recommended": 8,
        "runtime_id": "temurin-jdk8u514-b01-x64",
    }
    assert body["paper_java"] is None  # Paper does not provide 1.2.5


def test_fabric_down_keeps_everything_else(client: TestClient, sources: Sources) -> None:
    sources.fabric.online = False

    listed = client.get("/api/v1/catalog/versions").json()
    detail = client.get("/api/v1/catalog/versions/26.3").json()

    assert listed["fabric"] == {"available": False, "fetched_at": None, "stale": False}
    assert {version["fabric"] for version in listed["versions"]} == {None}
    assert listed["total"] == 14
    assert detail["fabric"]["availability"] == "unknown"
    assert detail["paper"]["availability"] == "available"


def test_neoforge_betas_only_are_not_installable(client: TestClient, sources: Sources) -> None:
    sources.neoforge.document = {"versions": ["26.3.0.119-beta"]}

    body = client.get("/api/v1/catalog/versions/26.3").json()

    assert body["neoforge"]["availability"] == "beta_only"
    assert body["neoforge"]["version"] is None
    assert body["version"]["neoforge"] is True


def test_neoforge_only_filter(client: TestClient, sources: Sources) -> None:
    body = client.get("/api/v1/catalog/versions", params={"neoforge_only": True}).json()

    assert [version["id"] for version in body["versions"]] == ["26.3"]


def test_neoforge_down_keeps_everything_else(client: TestClient, sources: Sources) -> None:
    sources.neoforge.online = False

    listed = client.get("/api/v1/catalog/versions").json()
    detail = client.get("/api/v1/catalog/versions/26.3").json()

    assert listed["neoforge"] == {"available": False, "fetched_at": None, "stale": False}
    assert {version["neoforge"] for version in listed["versions"]} == {None}
    assert detail["neoforge"]["availability"] == "unknown"
    assert detail["fabric"]["availability"] == "available"


# --------------------------------------------------------------------------- Forge


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("26.3", {"availability": "available", "version": "66.1.9", "latest": "66.1.10"}),
        ("1.18", {"availability": "latest_only", "version": None, "latest": "38.0.17"}),
        ("1.8", {"availability": "not_supported", "version": None, "latest": None}),
        ("1.2.5", {"availability": "unavailable", "version": None, "latest": None}),
    ],
)
def test_forge_of_a_version(
    client: TestClient, sources: Sources, version: str, expected: dict[str, object]
) -> None:
    body = client.get(f"/api/v1/catalog/versions/{version}").json()

    assert body["forge"] == expected


def test_forge_only_filter(client: TestClient, sources: Sources) -> None:
    body = client.get("/api/v1/catalog/versions", params={"forge_only": True}).json()

    assert [version["id"] for version in body["versions"]] == ["26.3", "1.18"]


def test_forge_down_keeps_everything_else(client: TestClient, sources: Sources) -> None:
    sources.forge.online = False

    listed = client.get("/api/v1/catalog/versions").json()
    detail = client.get("/api/v1/catalog/versions/26.3").json()

    assert listed["forge"] == {"available": False, "fetched_at": None, "stale": False}
    assert {version["forge"] for version in listed["versions"]} == {None}
    assert detail["forge"]["availability"] == "unknown"
    assert detail["paper"]["availability"] == "available"
