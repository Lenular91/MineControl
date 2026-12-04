import hashlib
import threading
from pathlib import Path

import httpx2
import pytest

from minecontrol.services.downloads import (
    MAX_REDIRECTS,
    DownloadCancelledError,
    ExpectedFile,
    download_verified,
    rename_with_retry,
)
from minecontrol.services.errors import UnavailableError
from minecontrol.services.remote import build_http_client

BODY = b"x" * 3_000_000  # several chunks
HOSTS = frozenset({"files.example.com", "cdn.example.com"})
URL = "https://files.example.com/server.jar"


def _expected(body: bytes = BODY, algorithm: str = "sha1", **overrides: object) -> ExpectedFile:
    digest = hashlib.new(algorithm, body, usedforsecurity=False).hexdigest()
    values: dict[str, object] = {
        "url": URL,
        "size": len(body),
        "algorithm": algorithm,
        "digest": digest,
    }
    values.update(overrides)
    return ExpectedFile(**values)  # type: ignore[arg-type]


def _client(handler: object) -> httpx2.Client:
    return build_http_client(transport=httpx2.MockTransport(handler))  # type: ignore[arg-type]


def _serve(body: bytes = BODY):  # type: ignore[no-untyped-def]
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "files.example.com":
            return httpx2.Response(302, headers={"Location": "https://cdn.example.com/x.jar"})
        return httpx2.Response(200, content=body)

    return handler


@pytest.mark.parametrize("algorithm", ["sha1", "sha256"])
def test_verified_download_through_a_redirect(tmp_path: Path, algorithm: str) -> None:
    target = tmp_path / "file"
    seen: list[tuple[int, int]] = []

    download_verified(
        _client(_serve()),
        _expected(algorithm=algorithm),
        target,
        HOSTS,
        progress=lambda done, total: seen.append((done, total)),
    )

    assert target.read_bytes() == BODY
    assert seen[0] == (0, len(BODY))
    assert seen[-1] == (len(BODY), len(BODY))


@pytest.mark.parametrize(
    "served",
    [
        BODY + b"!",  # larger than announced
        BODY[:-1],  # shorter
        b"y" * len(BODY),  # same size, other content
    ],
)
def test_wrong_files_are_refused(tmp_path: Path, served: bytes) -> None:
    with pytest.raises(UnavailableError) as error:
        download_verified(_client(_serve(served)), _expected(), tmp_path / "f", HOSTS)

    assert error.value.code in {"checksum_mismatch", "package_invalid"}


@pytest.mark.parametrize(
    "location",
    ["https://evil.example.net/x.jar", "http://cdn.example.com/x.jar"],
)
def test_redirects_outside_the_trusted_hosts_are_refused(tmp_path: Path, location: str) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(302, headers={"Location": location})

    with pytest.raises(UnavailableError) as error:
        download_verified(_client(handler), _expected(), tmp_path / "f", HOSTS)

    assert error.value.code == "package_invalid"


def test_untrusted_first_url(tmp_path: Path) -> None:
    with pytest.raises(UnavailableError):
        download_verified(
            _client(_serve()), _expected(url="https://evil.example.net/x"), tmp_path / "f", HOSTS
        )


def test_redirect_loops_stop(tmp_path: Path) -> None:
    calls = 0

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal calls
        calls += 1
        return httpx2.Response(302, headers={"Location": URL})

    with pytest.raises(UnavailableError) as error:
        download_verified(_client(handler), _expected(), tmp_path / "f", HOSTS)

    assert error.value.code == "source_unreachable"
    assert calls == MAX_REDIRECTS + 1


@pytest.mark.parametrize("status", [404, 500])
def test_http_errors(tmp_path: Path, status: int) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status)

    with pytest.raises(UnavailableError) as error:
        download_verified(_client(handler), _expected(), tmp_path / "f", HOSTS)

    assert error.value.code == "source_unreachable"


def test_offline(tmp_path: Path) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("offline", request=request)

    with pytest.raises(UnavailableError) as error:
        download_verified(_client(handler), _expected(), tmp_path / "f", HOSTS)

    assert error.value.code == "source_unreachable"


def test_cancel(tmp_path: Path) -> None:
    cancel = threading.Event()
    cancel.set()

    with pytest.raises(DownloadCancelledError):
        download_verified(_client(_serve()), _expected(), tmp_path / "f", HOSTS, cancel=cancel)


def test_rename_can_replace(tmp_path: Path) -> None:
    source, target = tmp_path / "new", tmp_path / "old"
    source.write_text("new")
    target.write_text("old")

    rename_with_retry(source, target, replace=True)

    assert target.read_text() == "new"
    assert not source.exists()
