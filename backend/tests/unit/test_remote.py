import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx2
import pytest

from minecontrol.services.errors import UnavailableError
from minecontrol.services.remote import (
    MAX_RESPONSE_BYTES,
    USER_AGENT,
    JsonCache,
    RemoteJson,
    build_http_client,
)

URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
START = datetime(2026, 12, 4, 18, 0, tzinfo=UTC)

Handler = Callable[[httpx2.Request], httpx2.Response]


class FakeClock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now


class Source:
    """Fake upstream: counts requests, can go offline."""

    def __init__(self) -> None:
        self.calls: list[httpx2.Request] = []
        self.online = True
        self.version = 1

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.calls.append(request)
        if not self.online:
            raise httpx2.ConnectError("offline", request=request)
        return httpx2.Response(200, json={"version": self.version})


@pytest.fixture
def source() -> Source:
    return Source()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def _remote(tmp_path: Path, handler: Handler, clock: FakeClock) -> RemoteJson:
    client = build_http_client(transport=httpx2.MockTransport(handler))
    return RemoteJson(client, JsonCache(tmp_path / "cache"), clock)


def test_requests_identify_minecontrol(tmp_path: Path, source: Source, clock: FakeClock) -> None:
    _remote(tmp_path, source, clock).get("manifest", URL, max_age=timedelta(hours=1))

    assert source.calls[0].headers["User-Agent"] == USER_AGENT
    assert USER_AGENT.startswith("MineControl/")
    assert "https://github.com/" in USER_AGENT


def test_fresh_cache_avoids_downloads(tmp_path: Path, source: Source, clock: FakeClock) -> None:
    remote = _remote(tmp_path, source, clock)

    first = remote.get("manifest", URL, max_age=timedelta(hours=1))
    clock.now += timedelta(minutes=59)
    second = remote.get("manifest", URL, max_age=timedelta(hours=1))

    assert len(source.calls) == 1
    assert first == second
    assert second.fetched_at == START
    assert not second.stale


def test_expired_cache_is_refreshed(tmp_path: Path, source: Source, clock: FakeClock) -> None:
    remote = _remote(tmp_path, source, clock)
    remote.get("manifest", URL, max_age=timedelta(hours=1))

    source.version = 2
    clock.now += timedelta(hours=1)
    result = remote.get("manifest", URL, max_age=timedelta(hours=1))

    assert result.data == {"version": 2}
    assert result.fetched_at == clock.now


@pytest.mark.parametrize("permanent", [False, True])
def test_locked_cache_does_not_break_refresh(
    tmp_path: Path,
    source: Source,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
    permanent: bool,
) -> None:
    remote = _remote(tmp_path, source, clock)
    remote.get("manifest", URL, max_age=None)
    source.version = 2
    clock.now += timedelta(hours=1)
    replace = Path.replace
    attempts = 0

    def locked(path: Path, target: Path) -> Path:
        nonlocal attempts
        if target == tmp_path / "cache" / "manifest.json":
            attempts += 1
            if permanent or attempts == 1:
                raise PermissionError("cache entry in use")
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", locked)
    monkeypatch.setattr("minecontrol.services.downloads.RENAME_DELAY_SECONDS", 0)
    result = remote.get("manifest", URL, max_age=None, force=True)

    assert result.data == {"version": 2}
    assert not result.stale
    assert result.fetched_at == clock.now
    assert attempts >= 2
    assert list((tmp_path / "cache").glob(".tmp-*")) == []
    # A lasting lock preserves the previous offline copy.
    source.online = False
    offline = remote.get("manifest", URL, max_age=None, force=True)
    assert offline.stale
    assert offline.data == {"version": 1 if permanent else 2}


def test_immutable_entries_never_expire(tmp_path: Path, source: Source, clock: FakeClock) -> None:
    remote = _remote(tmp_path, source, clock)
    remote.get("version-abc", URL, max_age=None)

    clock.now += timedelta(days=365)
    remote.get("version-abc", URL, max_age=None)

    assert len(source.calls) == 1


def test_force_refresh(tmp_path: Path, source: Source, clock: FakeClock) -> None:
    remote = _remote(tmp_path, source, clock)
    remote.get("manifest", URL, max_age=timedelta(hours=1))

    source.version = 2
    result = remote.get("manifest", URL, max_age=timedelta(hours=1), force=True)

    assert result.data == {"version": 2}
    assert len(source.calls) == 2


def test_cache_survives_a_restart(tmp_path: Path, source: Source, clock: FakeClock) -> None:
    _remote(tmp_path, source, clock).get("manifest", URL, max_age=timedelta(hours=1))

    result = _remote(tmp_path, source, clock).get("manifest", URL, max_age=timedelta(hours=1))

    assert result.data == {"version": 1}
    assert len(source.calls) == 1


def test_offline_serves_the_stale_cache(tmp_path: Path, source: Source, clock: FakeClock) -> None:
    remote = _remote(tmp_path, source, clock)
    remote.get("manifest", URL, max_age=timedelta(hours=1))

    source.online = False
    clock.now += timedelta(days=2)
    result = remote.get("manifest", URL, max_age=timedelta(hours=1), force=True)

    assert result.stale
    assert result.data == {"version": 1}
    assert result.fetched_at == START


def test_offline_without_cache_is_unavailable(
    tmp_path: Path, source: Source, clock: FakeClock
) -> None:
    source.online = False

    with pytest.raises(UnavailableError) as error:
        _remote(tmp_path, source, clock).get("manifest", URL, max_age=timedelta(hours=1))
    assert error.value.code == "source_unreachable"


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(500),
        httpx2.Response(404),
        httpx2.Response(200, content=b"<html>not json</html>"),
        httpx2.Response(200, content=b"x" * (MAX_RESPONSE_BYTES + 1)),
    ],
)
def test_bad_responses_are_unavailable_and_not_cached(
    tmp_path: Path, clock: FakeClock, response: httpx2.Response
) -> None:
    remote = _remote(tmp_path, lambda _: response, clock)

    with pytest.raises(UnavailableError):
        remote.get("manifest", URL, max_age=timedelta(hours=1))
    assert not (tmp_path / "cache" / "manifest.json").exists()


@pytest.mark.parametrize(
    "url",
    [
        "http://piston-meta.mojang.com/mc/game/version_manifest_v2.json",
        "https://evil.example/manifest.json",
        "https://piston-meta.mojang.com.evil.example/x.json",
        "file:///C:/Windows/win.ini",
    ],
)
def test_only_trusted_https_hosts(
    tmp_path: Path, source: Source, clock: FakeClock, url: str
) -> None:
    with pytest.raises(ValueError, match="Untrusted"):
        _remote(tmp_path, source, clock).get("manifest", url, max_age=None)
    assert source.calls == []


def test_redirect_to_an_untrusted_host_is_refused(tmp_path: Path, clock: FakeClock) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "piston-meta.mojang.com":
            return httpx2.Response(302, headers={"Location": "https://evil.example/x.json"})
        return httpx2.Response(200, json={"evil": True})

    with pytest.raises(UnavailableError) as error:
        _remote(tmp_path, handler, clock).get("manifest", URL, max_age=None)
    assert error.value.code == "source_invalid"


@pytest.mark.parametrize("key", ["", "../escape", "a/b", "UPPER", "con"])
def test_cache_keys_are_validated(tmp_path: Path, key: str) -> None:
    cache = JsonCache(tmp_path)

    with pytest.raises(ValueError):
        cache.write(key, {}, START)


def test_corrupt_cache_entries_are_ignored(
    tmp_path: Path, source: Source, clock: FakeClock
) -> None:
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    (cache_dir / "manifest.json").write_text("{broken", encoding="utf-8")

    result = _remote(tmp_path, source, clock).get("manifest", URL, max_age=timedelta(hours=1))

    assert result.data == {"version": 1}
    stored = json.loads((cache_dir / "manifest.json").read_text(encoding="utf-8"))
    assert stored["data"] == {"version": 1}
    assert list(cache_dir.glob(".tmp-*")) == []


def test_sha1_is_verified(tmp_path: Path, clock: FakeClock) -> None:
    body = b'{"id": "26.3"}'
    remote = _remote(tmp_path, lambda _: httpx2.Response(200, content=body), clock)

    good = remote.get(
        "good", URL, max_age=None, sha1=hashlib.sha1(body, usedforsecurity=False).hexdigest()
    )
    assert good.data == {"id": "26.3"}

    with pytest.raises(UnavailableError) as error:
        remote.get("bad", URL, max_age=None, sha1="0" * 40)
    assert error.value.code == "source_invalid"
    assert not (tmp_path / "cache" / "bad.json").exists()
