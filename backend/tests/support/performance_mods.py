"""The performance mods on Modrinth, without the network."""

import hashlib
import json
from typing import Any

import httpx2
import pytest

from minecontrol.services.performance_mods import PERFORMANCE_MODS
from support.mods import FABRIC_API_ID, _mod, _mod_bytes
from support.servers import Setup

LITHIUM, FERRITE, KRYPTON, MODERNFIX = (mod.project_id for mod in PERFORMANCE_MODS)
IDS = {"Lithium": LITHIUM, "FerriteCore": FERRITE, "Krypton": KRYPTON, "ModernFix": MODERNFIX}


def _cdn(project_id: str, version_id: str, file_name: str) -> str:
    return f"https://cdn.modrinth.com/data/{project_id}/versions/{version_id}/{file_name}"


def _published(
    project_id: str, name: str, data: bytes, *, requires: tuple[str, ...] = ()
) -> tuple[dict[str, Any], str]:
    version_id = f"{project_id[:4]}0001"
    file_name = f"{name.casefold().replace(' ', '-')}-fabric-1.0.0.jar"
    url = _cdn(project_id, version_id, file_name)
    version = {
        "id": version_id,
        "project_id": project_id,
        "name": f"{name} 1.0.0",
        "version_number": "1.0.0",
        "version_type": "release",
        "date_published": "2026-11-01T10:00:00Z",
        "files": [
            {
                "url": url,
                "filename": file_name,
                "primary": True,
                "size": len(data),
                "hashes": {"sha512": hashlib.sha512(data).hexdigest()},
            }
        ],
        "dependencies": [
            {"project_id": required, "dependency_type": "required"} for required in requires
        ],
    }
    return version, url


def _jar_of(name: str) -> bytes:
    return _mod_bytes(_mod(name.casefold(), name=name))


class Modrinth:
    """Modrinth's API and CDN for the four performance mods."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.documents: dict[str, Any] = {
            "/v2/projects": [{"id": FABRIC_API_ID, "title": "Fabric API"}]
        }
        self.down = False
        for name, project_id in IDS.items():
            self.publish(project_id, name, _jar_of(name))

    def publish(
        self, project_id: str, name: str, data: bytes, *, requires: tuple[str, ...] = ()
    ) -> str:
        version, url = _published(project_id, name, data, requires=requires)
        self.files[url] = data
        self.documents[f"/v2/project/{project_id}/version"] = [version]
        return url

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if self.down:
            return httpx2.Response(503)
        data = self.files.get(str(request.url))
        if data is not None:
            return httpx2.Response(200, content=data)
        document = self.documents.get(request.url.path)
        if document is None:
            return httpx2.Response(404)
        return httpx2.Response(200, content=json.dumps(document).encode())


@pytest.fixture
def optimized(created: Any, setup: Setup) -> Any:
    """Modrinth with Fabric API and the four mods; Lithium needs Fabric API."""
    for name, project_id in IDS.items():
        version, url = _published(
            project_id,
            name,
            _jar_of(name),
            requires=(FABRIC_API_ID,) if project_id == LITHIUM else (),
        )
        created.files[url] = _jar_of(name)
        created.documents[f"/v2/project/{project_id}/version"] = [version]
    return created
