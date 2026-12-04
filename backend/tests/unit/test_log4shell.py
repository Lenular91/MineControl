import hashlib
from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest

from minecontrol.db.models import ServerSoftware
from minecontrol.services.catalog import Channel, VersionSummary
from minecontrol.services.downloads import ExpectedFile
from minecontrol.services.errors import UnavailableError
from minecontrol.services.log4shell import (
    CONFIG_17_111,
    CONFIG_112_116,
    NO_LOOKUPS,
    Mitigation,
    ensure_config,
    mitigation_for,
)
from minecontrol.services.remote import build_http_client


def _version(released: str, *, log4shell: bool = True) -> VersionSummary:
    return VersionSummary(
        id="x",
        channel=Channel.RELEASE,
        released_at=datetime.fromisoformat(released).replace(tzinfo=UTC),
        historical=False,
        log4shell=log4shell,
    )


# Real release dates from Mojang's manifest.
@pytest.mark.parametrize(
    ("released", "expected"),
    [
        ("2013-10-25T13:00:00", "-Dlog4j.configurationFile=log4j2_17-111.xml"),  # 1.7.2
        ("2016-12-21T09:29:12", "-Dlog4j.configurationFile=log4j2_17-111.xml"),  # 1.11.2
        ("2017-06-02T13:50:27", "-Dlog4j.configurationFile=log4j2_112-116.xml"),  # 1.12
        ("2021-01-14T16:05:32", "-Dlog4j.configurationFile=log4j2_112-116.xml"),  # 1.16.5
        ("2021-01-20T14:56:29", "-Dlog4j.configurationFile=log4j2_112-116.xml"),  # 21w03a
        ("2021-06-08T11:00:40", NO_LOOKUPS),  # 1.17
        ("2021-11-30T09:16:29", NO_LOOKUPS),  # 1.18
    ],
)
def test_mojang_recommendations(released: str, expected: str) -> None:
    mitigation = mitigation_for(ServerSoftware.VANILLA, _version(released))

    assert mitigation is not None
    assert mitigation.jvm_args == (expected,)
    assert (mitigation.config is not None) == ("configurationFile" in expected)


def test_unaffected_versions_and_paper() -> None:
    assert (
        mitigation_for(ServerSoftware.VANILLA, _version("2026-09-15T11:23:02", log4shell=False))
        is None
    )
    assert mitigation_for(ServerSoftware.PAPER, _version("2019-01-01T00:00:00")) is None


def test_mojang_files_are_pinned_by_their_sha1() -> None:
    for config in (CONFIG_17_111, CONFIG_112_116):
        assert config.url.startswith("https://launcher.mojang.com/v1/objects/")
        assert config.digest in config.url


def _mitigation(body: bytes) -> Mitigation:
    sha1 = hashlib.sha1(body, usedforsecurity=False).hexdigest()
    url = f"https://launcher.mojang.com/v1/objects/{sha1}/log4j2_112-116.xml"
    return Mitigation(
        ("-Dlog4j.configurationFile=log4j2_112-116.xml",),
        ExpectedFile(url, len(body), "sha1", sha1),
    )


def test_ensure_config_downloads_once(tmp_path: Path) -> None:
    body = b"<Configuration>%msg{nolookups}</Configuration>"
    calls: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(str(request.url))
        return httpx2.Response(200, content=body)

    client = build_http_client(transport=httpx2.MockTransport(handler))
    ensure_config(client, _mitigation(body), tmp_path)
    ensure_config(client, _mitigation(body), tmp_path)

    assert (tmp_path / "log4j2_112-116.xml").read_bytes() == body
    assert len(calls) == 1
    assert [child.name for child in tmp_path.iterdir()] == ["log4j2_112-116.xml"]


def test_a_modified_config_is_replaced(tmp_path: Path) -> None:
    body = b"<Configuration/>"
    (tmp_path / "log4j2_112-116.xml").write_bytes(b"tampered")
    client = build_http_client(
        transport=httpx2.MockTransport(lambda request: httpx2.Response(200, content=body))
    )

    ensure_config(client, _mitigation(body), tmp_path)

    assert (tmp_path / "log4j2_112-116.xml").read_bytes() == body


def test_a_wrong_config_is_refused(tmp_path: Path) -> None:
    client = build_http_client(
        transport=httpx2.MockTransport(lambda request: httpx2.Response(200, content=b"evil!!!"))
    )

    with pytest.raises(UnavailableError):
        ensure_config(client, _mitigation(b"good!!!"), tmp_path)

    assert list(tmp_path.iterdir()) == []
