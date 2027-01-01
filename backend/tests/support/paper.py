"""Paper's download service, without the network."""

from typing import Any

import httpx2

from minecontrol.services.paper import API_URL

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
