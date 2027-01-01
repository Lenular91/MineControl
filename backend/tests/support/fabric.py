"""Fabric's metadata service, without the network."""

from typing import Any

import httpx2

from minecontrol.services.fabric import API_URL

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
                "-javaagent:evil.jar",  # never used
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
