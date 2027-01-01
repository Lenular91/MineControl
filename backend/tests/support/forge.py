"""Forge's list of versions, without the network."""

import httpx2

from minecontrol.services.forge import API_URL

# Shapes copied from the real promotions_slim.json (December 2026), trimmed.
PROMOTIONS = {
    "1.7.10_pre4-latest": "10.12.2.1149",  # pre-release key: ignored
    "1.12.2-latest": "14.23.5.2864",
    "1.12.2-recommended": "14.23.5.2859",
    "1.16.5-latest": "36.2.42",
    "1.16.5-recommended": "36.2.34",
    "1.20.1-recommended": "47.4.28",
    "1.20.1-latest": "47.4.29",
    "1.21.4-latest": "54.1.22",
    "1.21.4-recommended": "54.1.22",
    "26.1.1-latest": "63.0.2",  # no recommended build yet
    "26.3-latest": "66.1.9",
    "26.3-recommended": "66.1.9",
    "26.2-recommended": "65.1.5; calc",  # unexpected build: ignored
}


class Forge:
    def __init__(self) -> None:
        self.online = True
        self.requests: list[str] = []
        self.document: object = {
            "homepage": "https://files.minecraftforge.net/",
            "promos": PROMOTIONS,
        }

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(str(request.url))
        if not self.online:
            raise httpx2.ConnectError("offline", request=request)
        if str(request.url) != API_URL:
            return httpx2.Response(404, text="Not Found")
        return httpx2.Response(200, json=self.document)
