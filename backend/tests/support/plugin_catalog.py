"""Modrinth and Hangar for plugins, without the network."""

import json
from typing import Any

import httpx2

SHA512 = "ab" * 64
SHA256 = "cd" * 32


def _modrinth_version(**overrides: Any) -> dict[str, Any]:
    version: dict[str, Any] = {
        "id": "v1aaaaaa",
        "project_id": "LuckPrms",
        "name": "LuckPerms 5.5",
        "version_number": "5.5.0",
        "version_type": "release",
        "status": "listed",
        "date_published": "2026-11-01T10:00:00Z",
        "files": [
            {
                "url": "https://cdn.modrinth.com/data/LuckPrms/versions/v1/LuckPerms-5.5.0.jar",
                "filename": "LuckPerms-5.5.0.jar",
                "primary": True,
                "size": 1234,
                "hashes": {"sha512": SHA512.upper(), "sha1": "00" * 20},
            }
        ],
        "dependencies": [
            {"project_id": "VaultApi", "dependency_type": "required"},
            {"project_id": "Optional", "dependency_type": "optional"},
        ],
    }
    version.update(overrides)
    return version


def _hangar_version(**overrides: Any) -> dict[str, Any]:
    version: dict[str, Any] = {
        "name": "2.11.6",
        "createdAt": "2026-10-01T10:00:00Z",
        "channel": {"name": "Release"},
        "downloads": {
            "PAPER": {
                "fileInfo": {
                    "name": "PlaceholderAPI-2.11.6.jar",
                    "sizeBytes": 999,
                    "sha256Hash": SHA256,
                },
                "externalUrl": None,
                "downloadUrl": "https://hangarcdn.papermc.io/plugins/HelpChat/PlaceholderAPI/versions/2.11.6/PAPER/PlaceholderAPI-2.11.6.jar",
            }
        },
        "pluginDependencies": {
            "PAPER": [
                {"name": "Vault", "required": True, "projectId": None},
                {"name": "Extra", "required": False},
            ]
        },
    }
    version.update(overrides)
    return version


class PluginSources:
    """Modrinth and Hangar behind one fake transport; documents by path."""

    def __init__(self) -> None:
        self.documents: dict[str, Any] = {
            "/v2/search": {
                "hits": [
                    {
                        "project_id": "LuckPrms",
                        "slug": "luckperms",
                        "title": "LuckPerms",
                        "description": "A permissions plugin",
                        "author": "Luck",
                        "downloads": 5000,
                        "icon_url": "https://cdn.modrinth.com/icon.png",
                        "date_modified": "2026-11-01T10:00:00Z",
                        "categories": ["paper", "spigot", "management", "utility"],
                    },
                    {"project_id": "bad id!", "title": "Ignored"},
                ],
                "total_hits": 41,
            },
            "/v2/project/LuckPrms/version": [
                _modrinth_version(),
                _modrinth_version(
                    id="v2bbbbbb",
                    version_number="5.6.0-beta",
                    version_type="beta",
                    date_published="2026-11-20T10:00:00Z",
                    dependencies=[],
                ),
                _modrinth_version(id="v0hidden", status="draft"),
            ],
            "/v2/projects": [{"id": "VaultApi", "title": "Vault"}],
            "/api/v1/projects": {
                "pagination": {"count": 3},
                "result": [
                    {
                        "name": "PlaceholderAPI",
                        "namespace": {"owner": "HelpChat", "slug": "PlaceholderAPI"},
                        "description": "Placeholders",
                        "stats": {"downloads": 900},
                        "avatarUrl": "https://hangarcdn.papermc.io/avatars/p.webp",
                        "lastUpdated": "2026-10-01T10:00:00Z",
                        "category": "chat",
                    }
                ],
            },
            "/api/v1/projects/PlaceholderAPI/versions": {
                "result": [
                    _hangar_version(),
                    _hangar_version(
                        name="3.0.0",
                        createdAt="2026-11-01T10:00:00Z",
                        channel={"name": "Snapshot"},
                        downloads={
                            "PAPER": {
                                "fileInfo": None,
                                "externalUrl": "https://github.com/example/releases",
                                "downloadUrl": None,
                            }
                        },
                        pluginDependencies={},
                    ),
                    _hangar_version(name="velocity-only", downloads={"VELOCITY": {}}),
                ]
            },
        }
        self.down: set[str] = set()
        self.requests: list[httpx2.URL] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request.url)
        if request.url.host in self.down:
            raise httpx2.ConnectError("down", request=request)
        document = self.documents.get(request.url.path)
        if document is None:
            return httpx2.Response(404)
        return httpx2.Response(200, content=json.dumps(document).encode())

    def params(self, path: str) -> dict[str, str]:
        url = next(url for url in self.requests if url.path == path)
        return dict(url.params)

    def param_list(self, path: str, name: str) -> list[str]:
        url = next(url for url in self.requests if url.path == path)
        return url.params.get_list(name)
