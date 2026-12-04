from pathlib import Path
from typing import Any

import httpx2
import pytest

from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.paper import API_URL, PaperCatalog, PaperSupport
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

# Shapes copied from real Fill v3 responses (December 2026), trimmed.
PROJECT = {
    "project": {"id": "paper", "name": "Paper"},
    "versions": {
        "26.3": ["26.3", "26.3-rc-3"],
        "1.21": ["1.21.11", "1.21.11-rc3"],
        "1.7": ["1.7.10"],
        "weird": ["../etc", "Bad Version"],
    },
}


def _version(version_id: str, status: str, java: int) -> dict[str, Any]:
    return {
        "version": {
            "id": version_id,
            "support": {"status": status},
            "java": {"version": {"minimum": java}, "flags": {"recommended": []}},
        },
        "builds": [],
    }


def _build(number: int, channel: str, *, with_server: bool = True) -> dict[str, Any]:
    name = f"paper-26.3-{number}.jar"
    sha256 = f"{number:064x}"
    downloads = (
        {
            "server:default": {
                "name": name,
                "checksums": {"sha256": sha256},
                "size": 54_846_016,
                "url": f"https://fill-data.papermc.io/v1/objects/{sha256}/{name}",
            }
        }
        if with_server
        else {}
    )
    return {
        "id": number,
        "time": "2026-12-01T11:43:09Z",
        "channel": channel,
        "commits": [],
        "downloads": downloads,
    }


class Paper:
    def __init__(self) -> None:
        self.online = True
        self.requests: list[str] = []
        self.documents: dict[str, Any] = {
            API_URL: PROJECT,
            f"{API_URL}/versions/26.3": _version("26.3", "SUPPORTED", 25),
            f"{API_URL}/versions/26.3/builds": [
                _build(273, "ALPHA"),
                _build(272, "STABLE", with_server=False),
                _build(271, "STABLE"),
                _build(270, "BETA"),
                _build(260, "STABLE"),
            ],
            f"{API_URL}/versions/26.3-rc-3": _version("26.3-rc-3", "UNSUPPORTED", 25),
            f"{API_URL}/versions/26.3-rc-3/builds": [_build(1, "ALPHA")],
        }

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(str(request.url))
        if not self.online:
            raise httpx2.ConnectError("offline", request=request)
        document = self.documents.get(str(request.url))
        if document is None:
            return httpx2.Response(404, json={"ok": False, "error": "version_not_found"})
        return httpx2.Response(200, json=document)


@pytest.fixture
def paper() -> Paper:
    return Paper()


@pytest.fixture
def catalog(tmp_path: Path, paper: Paper) -> PaperCatalog:
    client = build_http_client(transport=httpx2.MockTransport(paper))
    return PaperCatalog(RemoteJson(client, JsonCache(tmp_path / "cache")))


def test_available_versions(catalog: PaperCatalog) -> None:
    result = catalog.versions()

    assert result.ids == {"26.3", "26.3-rc-3", "1.21.11", "1.21.11-rc3", "1.7.10"}
    assert not result.stale


def test_latest_stable_build_with_a_server_file(catalog: PaperCatalog) -> None:
    version = catalog.version("26.3")

    assert version.support is PaperSupport.SUPPORTED
    assert version.java_minimum == 25
    assert version.stable_build is not None
    assert version.stable_build.number == 271
    assert version.stable_build.sha256 == f"{271:064x}"
    assert version.stable_build.file_name == "paper-26.3-271.jar"
    assert version.experimental_builds == 2


def test_only_experimental_builds(catalog: PaperCatalog) -> None:
    version = catalog.version("26.3-rc-3")

    assert version.support is PaperSupport.UNSUPPORTED
    assert version.stable_build is None
    assert version.experimental_builds == 1


@pytest.mark.parametrize("version_id", ["1.2.5", "../etc", "Bad Version", ""])
def test_versions_paper_does_not_list(catalog: PaperCatalog, paper: Paper, version_id: str) -> None:
    with pytest.raises(NotFoundError) as error:
        catalog.version(version_id)

    assert error.value.code == "paper_version_not_found"
    assert paper.requests == [API_URL]  # never asked Paper about it


def test_paper_offline_without_cache(catalog: PaperCatalog, paper: Paper) -> None:
    paper.online = False

    with pytest.raises(UnavailableError):
        catalog.versions()


def test_paper_offline_with_cache(catalog: PaperCatalog, paper: Paper) -> None:
    catalog.version("26.3")
    paper.online = False

    assert catalog.versions(refresh=True).stale
    assert catalog.version("26.3").stable_build is not None


@pytest.mark.parametrize(
    ("url", "document"),
    [
        (API_URL, {"versions": ["26.3"]}),
        (f"{API_URL}/versions/26.3/builds", {"not": "a list"}),
        (f"{API_URL}/versions/26.3/builds", [{"id": 1, "channel": "STABLE"}]),
        (f"{API_URL}/versions/26.3", {"version": {"id": "26.3"}}),
    ],
)
def test_unexpected_responses(catalog: PaperCatalog, paper: Paper, url: str, document: Any) -> None:
    paper.documents[url] = document

    with pytest.raises(UnavailableError) as error:
        catalog.version("26.3")
    assert error.value.code == "source_invalid"
