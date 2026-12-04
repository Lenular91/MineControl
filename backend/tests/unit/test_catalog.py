import hashlib
import json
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

# Real ids, types and release times from Mojang's manifest (December 2026),
# chosen around every boundary the catalogue relies on.
VERSIONS = [
    ("26.4-rc-1", "snapshot", "2026-12-03T12:29:10+00:00"),
    ("26.3", "release", "2026-09-15T11:23:02+00:00"),
    ("22w03a", "snapshot", "2022-01-19T16:04:59+00:00"),
    ("1.18.1", "release", "2021-12-10T08:23:00+00:00"),
    ("1.18.1-rc3", "snapshot", "2021-12-10T03:36:38+00:00"),
    ("1.18", "release", "2021-11-30T09:16:29+00:00"),
    ("1.8.1-pre1", "snapshot", "2014-10-15T13:25:11+00:00"),
    ("1.8", "release", "2014-09-02T08:24:35+00:00"),
    ("1.8-pre3", "snapshot", "2014-08-28T09:40:54+00:00"),
    ("13w38a", "snapshot", "2013-09-19T16:34:21+00:00"),
    ("1.6.4", "release", "2013-09-19T15:52:37+00:00"),
    ("3D Shareware v1.34", "snapshot", "2019-04-01T11:18:08+00:00"),
    ("1.3", "snapshot", "2012-07-25T22:00:00+00:00"),
    ("1.2.5", "release", "2012-03-29T22:00:00+00:00"),
    ("1.2.4", "release", "2012-03-21T22:00:00+00:00"),
    ("b1.7.3", "old_beta", "2011-07-07T22:00:00+00:00"),
    ("rd-132211", "old_alpha", "2009-05-13T20:11:00+00:00"),
]

SERVER_26_3 = {
    "sha1": "a" * 40,
    "size": 62294556,
    "url": "https://piston-data.mojang.com/v1/objects/aaaa/server.jar",
}


def _document(version_id: str) -> bytes:
    document: dict[str, Any] = {"id": version_id, "downloads": {"client": {}}}
    if version_id == "26.3":
        document["downloads"]["server"] = SERVER_26_3
        document["javaVersion"] = {"component": "java-runtime-epsilon", "majorVersion": 25}
    elif version_id == "1.2.5":
        document["downloads"]["server"] = {**SERVER_26_3, "size": 1408470}
        # no javaVersion: old documents do not state it
    return json.dumps(document).encode()


def _url(version_id: str) -> str:
    return f"https://piston-meta.mojang.com/v1/packages/x/{version_id}.json"


def _manifest(**overrides: Any) -> dict[str, Any]:
    manifest: dict[str, Any] = {
        "latest": {"release": "26.3", "snapshot": "26.4-rc-1"},
        "versions": [
            {
                "id": version_id,
                "type": kind,
                "url": _url(version_id),
                "time": released,
                "releaseTime": released,
                "sha1": hashlib.sha1(_document(version_id), usedforsecurity=False).hexdigest(),
                "complianceLevel": 1,
            }
            for version_id, kind, released in VERSIONS
        ],
    }
    manifest.update(overrides)
    return manifest


class Mojang:
    def __init__(self) -> None:
        self.manifest: Any = _manifest()
        self.online = True
        self.requests: list[str] = []
        self.corrupt_documents = False

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(str(request.url))
        if not self.online:
            raise httpx2.ConnectError("offline", request=request)
        if str(request.url) == MANIFEST_URL:
            return httpx2.Response(200, json=self.manifest)
        for version_id, _, _ in VERSIONS:
            if request.url == httpx2.URL(_url(version_id)):
                body = _document(version_id)
                return httpx2.Response(200, content=body + b" " if self.corrupt_documents else body)
        return httpx2.Response(404)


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
