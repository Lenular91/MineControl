"""Download JSON metadata from trusted sources, with an on-disk cache.

Only HTTPS requests to an allowlist of official hosts are made. Responses are
size-limited and cached in ``cache/``; when a source cannot be reached, the
last cached copy is served and flagged as stale, so MineControl keeps working
offline. Server files are not downloaded here (installation, phase 7).
"""

import hashlib
import json
import logging
import os
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2

from minecontrol import __version__
from minecontrol.core.paths import resolve_within
from minecontrol.db.types import utc_now
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ServiceError, UnavailableError

logger = logging.getLogger(__name__)

# PaperMC requires an identifying User-Agent with a contact URL.
USER_AGENT = f"MineControl/{__version__} (https://github.com/Lenular91/MineControl)"
TRUSTED_HOSTS = frozenset(
    {
        "piston-meta.mojang.com",
        "launchermeta.mojang.com",
        "fill.papermc.io",
        "api.adoptium.net",
        "api.modrinth.com",  # plugin catalogue (ADR 0020)
        "hangar.papermc.io",  # plugin catalogue (ADR 0020)
        "meta.fabricmc.net",  # Fabric versions and server profiles (ADR 0024)
        "maven.neoforged.net",  # NeoForge versions (ADR 0026)
        "files.minecraftforge.net",  # Forge promotions (ADR 0027)
        "resources.download.minecraft.net",  # game translations, by sha1 (ADR 0033)
    }
)
MAX_RESPONSE_BYTES = 16 * 1024 * 1024
_KEY = re.compile(r"[a-z0-9][a-z0-9._-]{0,127}")

Clock = Callable[[], datetime]


def build_http_client(transport: httpx2.BaseTransport | None = None) -> httpx2.Client:
    """Shared client: identified, with timeouts, redirects limited to HTTPS."""
    return httpx2.Client(
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=httpx2.Timeout(30.0, connect=10.0),
        follow_redirects=True,
        max_redirects=3,
        transport=transport,
    )


def check_trusted_url(url: str) -> httpx2.URL:
    parsed = httpx2.URL(url)
    if parsed.scheme != "https" or parsed.host not in TRUSTED_HOSTS:
        raise ValueError(f"Untrusted URL: {url!r}")
    return parsed


@dataclass(frozen=True, slots=True)
class CachedJson:
    data: Any
    fetched_at: datetime
    stale: bool  # served from the cache because the source could not be reached


class JsonCache:
    """One JSON file per key, written atomically: ``{"fetched_at", "data"}``."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def _path(self, key: str) -> Path:
        if not _KEY.fullmatch(key):
            raise ValueError(f"Invalid cache key: {key!r}")
        return resolve_within(self.directory, f"{key}.json")

    def read(self, key: str) -> tuple[Any, datetime] | None:
        path = self._path(key)
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            return envelope["data"], datetime.fromisoformat(envelope["fetched_at"])
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError):
            logger.warning("Ignoring unreadable cache entry %s", path.name)
            return None

    def write(self, key: str, data: Any, fetched_at: datetime) -> None:
        path = self._path(key)
        self.directory.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"fetched_at": fetched_at.isoformat(), "data": data})
        handle, temporary = tempfile.mkstemp(dir=self.directory, prefix=".tmp-", suffix=".json")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                file.write(payload)
            rename_with_retry(Path(temporary), path, replace=True)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise


class RemoteJson:
    def __init__(self, client: httpx2.Client, cache: JsonCache, clock: Clock = utc_now) -> None:
        self.client = client
        self.cache = cache
        self.clock = clock

    def get(
        self,
        key: str,
        url: str,
        *,
        max_age: timedelta | None,
        force: bool = False,
        sha1: str | None = None,
    ) -> CachedJson:
        """Cached copy if younger than ``max_age`` (``None``: never expires,
        for immutable documents), otherwise a fresh download. ``force`` skips
        the cache unless the source cannot be reached. ``sha1``, when the
        source publishes it, is checked against the downloaded bytes."""
        cached = self.cache.read(key)
        now = self.clock()
        if cached is not None and not force:
            data, fetched_at = cached
            if max_age is None or now - fetched_at < max_age:
                return CachedJson(data, fetched_at, stale=False)

        try:
            data = self._download(url, sha1)
        except UnavailableError:
            if cached is None:
                raise
            logger.warning("Using cached %s: source unreachable", key)
            return CachedJson(cached[0], cached[1], stale=True)

        try:
            self.cache.write(key, data, now)
        except OSError as exc:
            # The verified download is still usable if Windows keeps the cache locked.
            logger.warning("Could not cache %s (%s)", key, type(exc).__name__)
        return CachedJson(data, now, stale=False)

    def fetch(self, url: str, *, missing: ServiceError) -> Any:
        """A fresh download, never cached (search results); ``missing`` is raised on 404."""
        return self._download(url, None, missing=missing)

    def post(self, url: str, payload: object) -> Any:
        """A fresh answer to a JSON request (lookups by hash), never cached."""
        return self._download(url, None, payload=payload)

    def _download(
        self,
        url: str,
        sha1: str | None,
        *,
        missing: ServiceError | None = None,
        payload: object = None,
    ) -> Any:
        check_trusted_url(url)
        try:
            request = (
                self.client.stream("GET", url)
                if payload is None
                else self.client.stream("POST", url, json=payload)
            )
            with request as response:
                if missing is not None and response.status_code == 404:
                    raise missing
                response.raise_for_status()
                # Redirects must stay on trusted HTTPS hosts too.
                check_trusted_url(str(response.url))
                body = bytearray()
                for chunk in response.iter_bytes():
                    body += chunk
                    if len(body) > MAX_RESPONSE_BYTES:
                        raise UnavailableError("source_invalid", "Response too large.")
            # SHA-1 is what Mojang publishes: it detects corruption; HTTPS to a
            # trusted host provides authenticity.
            if (
                sha1 is not None
                and hashlib.sha1(body, usedforsecurity=False).hexdigest() != sha1.lower()
            ):
                raise ValueError("SHA-1 mismatch")
            return json.loads(body)
        except httpx2.HTTPError as exc:
            logger.warning("Download failed: %s (%s)", url, exc)
            raise UnavailableError(
                "source_unreachable", "The source could not be reached."
            ) from exc
        except ValueError as exc:  # invalid JSON or redirect to an untrusted URL
            logger.warning("Invalid response from %s: %s", url, exc)
            raise UnavailableError(
                "source_invalid", "The source sent an invalid response."
            ) from exc
