"""The Java packages of Adoptium and GitHub, without the network."""

import hashlib
import io
import threading
import zipfile
from datetime import UTC, datetime
from typing import Any

import httpx2

from minecontrol.core.system import JAVA_FILE
from minecontrol.services.adoptium import JavaPackage

GITHUB_URL = "https://github.com/adoptium/temurin21-binaries/releases/download/x/jre.zip"
CDN_URL = "https://release-assets.githubusercontent.com/github-production-release-asset/1/2"
RELEASE_21 = 'IMPLEMENTOR="Eclipse Adoptium"\nJAVA_VERSION="21.0.13"\nOS_ARCH="amd64"\n'


def _zip(entries: dict[str, bytes], *, symlink: str | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, content in entries.items():
            bundle.writestr(name, content)
        if symlink:
            info = zipfile.ZipInfo(symlink)
            info.external_attr = 0o120777 << 16
            bundle.writestr(info, "../../outside")
    return buffer.getvalue()


def _jre(root: str = "jdk-21.0.13.1+2-jre", release: str = RELEASE_21) -> bytes:
    return _zip(
        {
            f"{root}/bin/{JAVA_FILE}": b"MZ",
            f"{root}/bin/javaw.exe": b"MZ",
            f"{root}/release": release.encode(),
            f"{root}/lib/modules": b"x" * 1000,
        }
    )


def _package(body: bytes, **overrides: object) -> JavaPackage:
    values: dict[str, object] = {
        "major": 21,
        "version": "21.0.13.1+2-LTS",
        "release_name": "jdk-21.0.13.1+2",
        "architecture": "x64",
        "file_name": "OpenJDK21U-jre_x64_windows_hotspot_21.0.13.1_2.zip",
        "url": GITHUB_URL,
        "sha256": hashlib.sha256(body).hexdigest(),
        "size": len(body),
        "published_at": datetime(2026, 11, 20, tzinfo=UTC),
    }
    values.update(overrides)
    return JavaPackage(**values)  # type: ignore[arg-type]


class GitHub:
    """github.com redirects to the CDN, like the real release downloads."""

    def __init__(self, body: bytes) -> None:
        self.body = body
        self.redirect_to = CDN_URL
        self.requests: list[str] = []
        self.gate: threading.Event | None = None

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(str(request.url))
        if request.url.host == "github.com":
            return httpx2.Response(302, headers={"Location": self.redirect_to})
        if self.gate is not None:
            self.gate.wait(5)
        return httpx2.Response(200, content=self.body)


# Shapes copied from real Adoptium v3 responses (December 2026), trimmed.
AVAILABLE = {
    "available_lts_releases": [8, 11, 17, 21, 25],
    "available_releases": [8, 11, 16, 17, 21, 25, 26, 27],
    "most_recent_lts": 25,
    "most_recent_feature_release": 27,
}


def _asset(
    major: int, version: str, *, updated: str = "2026-11-20T09:48:09Z", **binary: Any
) -> dict[str, Any]:
    name = f"OpenJDK{major}U-jre_x64_windows_hotspot_{version}.zip"
    return {
        "binary": {
            "architecture": "x64",
            "image_type": "jre",
            "os": "windows",
            "jvm_impl": "hotspot",
            "updated_at": updated,
            "package": {
                "name": name,
                "link": f"https://github.com/adoptium/temurin{major}-binaries/releases/download/x/{name}",
                "checksum": f"{major:064x}",
                "size": 58_599_439,
            },
            **binary,
        },
        "release_name": f"jdk-{version}",
        "vendor": "eclipse",
        "version": {"major": major, "openjdk_version": f"{version}-LTS"},
    }


class Adoptium:
    def __init__(self) -> None:
        self.online = True
        self.requests: list[httpx2.URL] = []
        self.assets: dict[int, Any] = {
            25: [_asset(25, "25.0.5.1+2")],
            21: [
                _asset(21, "21.0.12+7", updated="2026-07-01T00:00:00Z"),
                _asset(21, "21.0.13.1+2"),
                _asset(21, "21.0.13-jdk", image_type="jdk"),
            ],
            16: [],
        }

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request.url)
        if not self.online:
            raise httpx2.ConnectError("offline", request=request)
        if request.url.path == "/v3/info/available_releases":
            return httpx2.Response(200, json=AVAILABLE)
        major = int(request.url.path.split("/")[4])
        if major not in self.assets:
            return httpx2.Response(404)
        return httpx2.Response(200, json=self.assets[major])
