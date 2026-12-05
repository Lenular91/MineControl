"""Verified file downloads from a closed list of hosts.

Shared by Java runtimes (GitHub), server jars (Mojang, Paper) and plugins
(Modrinth, Hangar):

- HTTPS only, to the hosts the caller trusts; redirects are followed by hand
  and each hop is checked, so a redirect can never leave that list;
- the size is bounded by the size the source announced;
- the checksum (SHA-1, SHA-256 or SHA-512, as published) is computed while streaming;
- the download can be cancelled between chunks.

Nothing downloaded is executed here.
"""

import hashlib
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import httpx2

from minecontrol.services.errors import UnavailableError

logger = logging.getLogger(__name__)

MAX_REDIRECTS = 5
CHUNK_SIZE = 1024 * 1024
RENAME_ATTEMPTS = 20
RENAME_DELAY_SECONDS = 0.25  # up to 5 s

HashAlgorithm = Literal["sha1", "sha256", "sha512"]
DownloadProgress = Callable[[int, int], None]  # received, total bytes


class DownloadCancelledError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class ExpectedFile:
    """What the source published about a file: where, how big, which checksum."""

    url: str
    size: int
    algorithm: HashAlgorithm
    digest: str  # lowercase hexadecimal


def _check_url(url: httpx2.URL, hosts: frozenset[str]) -> None:
    if url.scheme != "https" or url.host not in hosts:
        raise UnavailableError("package_invalid", "Download redirected to an untrusted host.")


def download_verified(
    client: httpx2.Client,
    expected: ExpectedFile,
    destination: Path,
    hosts: frozenset[str],
    *,
    progress: DownloadProgress | None = None,
    cancel: threading.Event | None = None,
) -> None:
    """Stream ``expected`` to ``destination``; raise if it is not exactly that file.

    The caller owns ``destination``: on failure it may be partly written and
    must be deleted.
    """
    report = progress or (lambda received, total: None)
    stop = cancel or threading.Event()
    url = httpx2.URL(expected.url)
    digest = hashlib.new(expected.algorithm, usedforsecurity=expected.algorithm != "sha1")
    received = 0
    try:
        for _ in range(MAX_REDIRECTS + 1):
            _check_url(url, hosts)
            request = client.build_request(
                "GET", url, headers={"Accept": "application/octet-stream"}
            )
            response = client.send(request, stream=True, follow_redirects=False)
            try:
                if response.is_redirect:
                    url = url.join(response.headers["Location"])
                    continue
                response.raise_for_status()
                report(0, expected.size)
                with destination.open("wb") as file:
                    for chunk in response.iter_bytes(CHUNK_SIZE):
                        if stop.is_set():
                            raise DownloadCancelledError
                        received += len(chunk)
                        if received > expected.size:
                            raise UnavailableError(
                                "package_invalid", "The download is larger than announced."
                            )
                        digest.update(chunk)
                        file.write(chunk)
                        report(received, expected.size)
                break
            finally:
                response.close()
        else:
            raise UnavailableError("source_unreachable", "Too many redirects.")
    except httpx2.HTTPError as exc:
        logger.warning("Download of %s failed: %s", expected.url, exc)
        raise UnavailableError("source_unreachable", "The download failed.") from exc

    if received != expected.size or digest.hexdigest() != expected.digest:
        raise UnavailableError(
            "checksum_mismatch", "The downloaded file does not match its published checksum."
        )


def rename_with_retry(source: Path, target: Path, *, replace: bool = False) -> None:
    """Rename, retrying briefly: antivirus scans lock freshly written files on Windows."""
    for attempt in range(RENAME_ATTEMPTS):
        try:
            if replace:
                source.replace(target)
            else:
                source.rename(target)
            return
        except PermissionError:
            if attempt == RENAME_ATTEMPTS - 1:
                raise
            time.sleep(RENAME_DELAY_SECONDS)
