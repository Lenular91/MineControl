from pathlib import Path
from typing import Any

import httpx2
import pytest

from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.paper import API_URL, PaperCatalog, PaperSupport
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from support.paper import Paper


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
