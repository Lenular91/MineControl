from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2
import pytest

from minecontrol.services.catalog import (
    MANIFEST_URL,
    Channel,
    MojangCatalog,
)
from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from support.mojang import Mojang, _manifest


@pytest.fixture
def mojang() -> Mojang:
    return Mojang()


@pytest.fixture
def catalog(tmp_path: Path, mojang: Mojang) -> MojangCatalog:
    client = build_http_client(transport=httpx2.MockTransport(mojang))
    return MojangCatalog(RemoteJson(client, JsonCache(tmp_path / "cache")))


# --------------------------------------------------------------------------- list


def test_only_versions_with_a_server_newest_first(catalog: MojangCatalog) -> None:
    ids = [version.id for version in catalog.catalog().versions]

    assert ids == [
        "26.4-rc-1",
        "26.3",
        "22w03a",
        "1.18.1",
        "1.18.1-rc3",
        "1.18",
        "3D Shareware v1.34",
        "1.8.1-pre1",
        "1.8",
        "1.8-pre3",
        "13w38a",
        "1.6.4",
        "1.3",
        "1.2.5",
    ]


def test_channels_and_latest(catalog: MojangCatalog) -> None:
    result = catalog.catalog()
    channels = {version.id: version.channel for version in result.versions}

    assert channels["26.3"] is Channel.RELEASE
    assert channels["1.18.1-rc3"] is Channel.SNAPSHOT
    assert channels["3D Shareware v1.34"] is Channel.SNAPSHOT
    assert (result.latest_release, result.latest_snapshot) == ("26.3", "26.4-rc-1")
    assert result.versions[0].released_at == datetime(2026, 12, 3, 12, 29, 10, tzinfo=UTC)


def test_historical_versions_are_older_than_1_8(catalog: MojangCatalog) -> None:
    historical = {version.id for version in catalog.catalog().versions if version.historical}

    assert historical == {"1.8-pre3", "13w38a", "1.6.4", "1.3", "1.2.5"}


def test_log4shell_range(catalog: MojangCatalog) -> None:
    vulnerable = {version.id for version in catalog.catalog().versions if version.log4shell}

    assert vulnerable == {
        "1.18.1-rc3",
        "1.18",
        "3D Shareware v1.34",
        "1.8.1-pre1",
        "1.8",
        "1.8-pre3",
        "13w38a",
    }


def test_manifest_is_cached_for_an_hour(catalog: MojangCatalog, mojang: Mojang) -> None:
    catalog.catalog()
    catalog.catalog()
    assert mojang.requests.count(MANIFEST_URL) == 1

    catalog.catalog(refresh=True)
    assert mojang.requests.count(MANIFEST_URL) == 2


def test_offline_uses_the_cached_list(catalog: MojangCatalog, mojang: Mojang) -> None:
    fetched = catalog.catalog().fetched_at
    mojang.online = False

    result = catalog.catalog(refresh=True)

    assert result.stale
    assert result.fetched_at == fetched
    assert len(result.versions) == 14


def test_offline_without_cache(catalog: MojangCatalog, mojang: Mojang) -> None:
    mojang.online = False

    with pytest.raises(UnavailableError) as error:
        catalog.catalog()
    assert error.value.code == "source_unreachable"


@pytest.mark.parametrize(
    "manifest",
    [
        {"unexpected": True},
        _manifest(versions=[{"id": "1.0"}]),
        _manifest(versions=[{**_manifest()["versions"][0], "sha1": "not-a-sha1"}]),
    ],
)
def test_unexpected_manifest_is_reported(
    catalog: MojangCatalog, mojang: Mojang, manifest: Any
) -> None:
    mojang.manifest = manifest

    with pytest.raises(UnavailableError) as error:
        catalog.catalog()
    assert error.value.code == "source_invalid"


def test_latest_without_a_server_is_not_reported(catalog: MojangCatalog, mojang: Mojang) -> None:
    mojang.manifest = _manifest(latest={"release": "1.2.4", "snapshot": "26.4-rc-1"})

    assert catalog.catalog().latest_release is None


# --------------------------------------------------------------------------- detail


def test_version_detail(catalog: MojangCatalog) -> None:
    detail = catalog.version("26.3")

    assert detail.version.id == "26.3"
    assert detail.java_major == 25
    assert detail.server is not None
    assert (detail.server.sha1, detail.server.size) == ("a" * 40, 62294556)


def test_old_versions_default_to_java_8(catalog: MojangCatalog) -> None:
    assert catalog.version("1.2.5").java_major == 8


def test_version_without_server_download(catalog: MojangCatalog) -> None:
    assert catalog.version("1.18").server is None


def test_version_documents_are_cached_forever(catalog: MojangCatalog, mojang: Mojang) -> None:
    catalog.version("26.3")
    mojang.online = False

    assert catalog.version("26.3").java_major == 25


@pytest.mark.parametrize("version_id", ["1.2.4", "b1.7.3", "nope", ""])
def test_unknown_or_serverless_versions(catalog: MojangCatalog, version_id: str) -> None:
    with pytest.raises(NotFoundError) as error:
        catalog.version(version_id)
    assert error.value.code == "version_not_found"


def test_tampered_version_document_is_refused(catalog: MojangCatalog, mojang: Mojang) -> None:
    mojang.corrupt_documents = True

    with pytest.raises(UnavailableError) as error:
        catalog.version("26.3")
    assert error.value.code == "source_invalid"


def test_manifest_refresh_window(tmp_path: Path, mojang: Mojang) -> None:
    now = [datetime(2026, 12, 4, 18, 0, tzinfo=UTC)]
    client = build_http_client(transport=httpx2.MockTransport(mojang))
    catalog = MojangCatalog(RemoteJson(client, JsonCache(tmp_path), lambda: now[0]))

    catalog.catalog()
    now[0] += timedelta(minutes=61)
    catalog.catalog()

    assert mojang.requests.count(MANIFEST_URL) == 2
