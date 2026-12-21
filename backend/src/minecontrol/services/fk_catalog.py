"""Only publisher-linked Java ZIPs. Never accept a user-supplied URL or run a download."""

import re
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import httpx2

from minecontrol.services.errors import UnavailableError
from minecontrol.services.remote import USER_AGENT

FILES = {
    "gfight": ("o6hbaj4cnogx6gz", "FallenKingdoms_GFight_Invitational.zip"),
    "fk10": ("t9puklt2jgiljz1", "Pack_FallenKingdoms_X.zip"),
}
OLD_SCHOOL = "https://drive.usercontent.google.com/download?id=17TjRCF7M5rtMfS8qLZNzoK0p5mua7KAL&export=download"
MAX_PACKAGE = 512 * 1024**2


def unavailable() -> UnavailableError:
    return UnavailableError("fk_map_download", "Download unavailable. Import the author's ZIP.")


class _Page(HTMLParser):
    url = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "a" and attributes.get("id") == "downloadButton":
            self.url = attributes.get("href") or ""


def _link(client: httpx2.Client, key: str) -> str:
    if key == "oldschool":
        return OLD_SCHOOL
    code, filename = FILES[key]
    page = _Page()
    with client.stream(
        "GET", f"https://www.mediafire.com/file/{code}/{filename}/file", follow_redirects=False
    ) as response:
        response.raise_for_status()
        size = 0
        for part in response.iter_bytes():
            size += len(part)
            if size > 2_000_000:
                raise unavailable()
            page.feed(part.decode("utf-8", "replace"))
            if page.url:
                break
    url = urlsplit(page.url)
    if (
        url.scheme != "https"
        or not re.fullmatch(r"download[0-9]{1,6}\.mediafire\.com", url.netloc)
        or f"/{code}/" not in url.path
        or not url.path.lower().endswith(".zip")
        or len(page.url) > 4096
        or "\\" in page.url
    ):
        raise unavailable()
    return page.url


def download(key: str, destination: Path, transport: httpx2.BaseTransport | None = None) -> None:
    until = time.monotonic() + 180
    try:
        with httpx2.Client(
            transport=transport,
            headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"},
            timeout=25.0,
            follow_redirects=False,
        ) as client:
            url = _link(client, key)
            with (
                client.stream("GET", url, follow_redirects=False) as response,
                destination.open("xb") as target,
            ):
                response.raise_for_status()
                for part in response.iter_bytes():
                    if target.tell() + len(part) > MAX_PACKAGE or time.monotonic() > until:
                        raise unavailable()
                    target.write(part)
        with destination.open("rb") as stream:
            if stream.read(4) != b"PK\x03\x04":
                raise unavailable()
    except (httpx2.HTTPError, ValueError, KeyError) as exc:
        raise unavailable() from exc
