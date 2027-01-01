"""Mojang's list of versions, without the network."""

import hashlib
import json
from typing import Any

import httpx2

from minecontrol.services.catalog import MANIFEST_URL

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
