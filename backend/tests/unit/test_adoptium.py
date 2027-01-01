from pathlib import Path
from typing import Any

import httpx2
import pytest

from minecontrol.services.adoptium import API_URL, AdoptiumCatalog, machine_architecture
from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from support.java_sources import Adoptium, _asset


@pytest.fixture
def adoptium() -> Adoptium:
    return Adoptium()


@pytest.fixture
def catalog(tmp_path: Path, adoptium: Adoptium) -> AdoptiumCatalog:
    client = build_http_client(transport=httpx2.MockTransport(adoptium))
    return AdoptiumCatalog(
        RemoteJson(client, JsonCache(tmp_path / "cache")), architecture="x64", system="windows"
    )


def test_lts_releases(catalog: AdoptiumCatalog) -> None:
    releases = catalog.releases()

    assert releases.lts == (8, 11, 17, 21, 25)
    assert not releases.stale


def test_latest_jre(catalog: AdoptiumCatalog, adoptium: Adoptium) -> None:
    package = catalog.latest_jre(25)

    assert package.version == "25.0.5.1+2-LTS"
    assert package.release_name == "jdk-25.0.5.1+2"
    assert package.file_name == "OpenJDK25U-jre_x64_windows_hotspot_25.0.5.1+2.zip"
    assert package.sha256 == f"{25:064x}"
    assert package.url.startswith("https://github.com/adoptium/")
    query = adoptium.requests[-1].params
    assert dict(query) == {
        "architecture": "x64",
        "image_type": "jre",
        "os": "windows",
        "vendor": "eclipse",
    }


def test_linux_gets_its_own_package(tmp_path: Path, adoptium: Adoptium) -> None:
    name = "OpenJDK25U-jre_x64_linux_hotspot_25.0.5.1_2.tar.gz"
    linux = _asset(25, "25.0.5.1+2", os="linux")
    linux["binary"]["package"]["name"] = name
    adoptium.assets[25].append(linux)
    client = build_http_client(transport=httpx2.MockTransport(adoptium))
    remote = RemoteJson(client, JsonCache(tmp_path / "cache"))

    assert AdoptiumCatalog(remote, "x64", "linux").latest_jre(25).file_name == name
    assert adoptium.requests[-1].params["os"] == "linux"


def test_latest_jre_picks_the_newest_matching_package(catalog: AdoptiumCatalog) -> None:
    assert catalog.latest_jre(21).version == "21.0.13.1+2-LTS"


@pytest.mark.parametrize("major", [16, 3, 100])
def test_no_runtime_published(catalog: AdoptiumCatalog, major: int) -> None:
    with pytest.raises(NotFoundError) as error:
        catalog.latest_jre(major)
    assert error.value.code == "java_not_available"


def test_unknown_major_is_unavailable(catalog: AdoptiumCatalog) -> None:
    with pytest.raises(UnavailableError):
        catalog.latest_jre(12)  # Adoptium answers 404


def test_cached_offline(catalog: AdoptiumCatalog, adoptium: Adoptium) -> None:
    catalog.latest_jre(25)
    catalog.releases()
    adoptium.online = False

    assert catalog.latest_jre(25).major == 25
    assert catalog.releases(refresh=True).stale


@pytest.mark.parametrize(
    "asset",
    [
        {"binary": {}},
        _asset(
            25,
            "x",
            package={
                "name": "a.zip",
                "link": "https://github.com/a.zip",
                "checksum": "bad",
                "size": 1,
            },
        ),
        _asset(
            25,
            "x",
            package={
                "name": "../../evil.zip",
                "link": "https://github.com/a",
                "checksum": "0" * 64,
                "size": 1,
            },
        ),
        _asset(
            25,
            "x",
            package={
                "name": "a.msi",
                "link": "https://github.com/a",
                "checksum": "0" * 64,
                "size": 1,
            },
        ),
    ],
)
def test_unexpected_assets(catalog: AdoptiumCatalog, adoptium: Adoptium, asset: Any) -> None:
    adoptium.assets[25] = [asset]

    with pytest.raises(UnavailableError) as error:
        catalog.latest_jre(25)
    assert error.value.code == "source_invalid"


def test_machine_architecture() -> None:
    assert machine_architecture() in {"x64", "aarch64"}


def test_api_url_is_trusted() -> None:
    from minecontrol.services.remote import check_trusted_url

    assert check_trusted_url(f"{API_URL}/info/available_releases").host == "api.adoptium.net"
