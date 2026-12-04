import hashlib
import io
import threading
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest

from minecontrol.services.adoptium import JavaPackage
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    UnavailableError,
)
from minecontrol.services.java_installs import JavaInstaller
from minecontrol.services.java_runtimes import (
    InstallCancelledError,
    InstallPhase,
    RuntimeStore,
    runtime_id,
)
from minecontrol.services.remote import build_http_client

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
            f"{root}/bin/java.exe": b"MZ",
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


def _client(handler: GitHub) -> httpx2.Client:
    return build_http_client(transport=httpx2.MockTransport(handler))


@pytest.fixture
def store(tmp_path: Path) -> RuntimeStore:
    return RuntimeStore(tmp_path / "runtimes")


# --------------------------------------------------------------------------- install


def test_install_through_the_cdn_redirect(store: RuntimeStore) -> None:
    body = _jre()
    github = GitHub(body)
    phases: list[InstallPhase] = []

    runtime = store.install(
        _package(body), _client(github), progress=lambda phase, done, total: phases.append(phase)
    )

    assert runtime.id == "temurin-jdk-21.0.13.1_2-x64"
    assert runtime.major == 21
    assert runtime.java_exe.is_file()
    assert runtime.home == store.directory / runtime.id
    assert github.requests == [GITHUB_URL, CDN_URL]
    assert phases[0] is InstallPhase.DOWNLOADING
    assert {InstallPhase.VERIFYING, InstallPhase.EXTRACTING} <= set(phases)
    assert [item.id for item in store.list()] == [runtime.id]
    assert sorted(path.name for path in store.directory.iterdir()) == [".downloads", runtime.id]
    assert list((store.directory / ".downloads").iterdir()) == []


def test_install_is_idempotent(store: RuntimeStore) -> None:
    body = _jre()
    github = GitHub(body)
    first = store.install(_package(body), _client(github))

    second = store.install(_package(body), _client(github))

    assert second == first
    assert len(github.requests) == 2  # no second download


def test_runtime_id() -> None:
    assert runtime_id(_package(b"x", release_name="jdk8u514-b01")) == "temurin-jdk8u514-b01-x64"


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"sha256": "0" * 64}, "checksum_mismatch"),
        ({"size": 10}, "package_invalid"),  # larger than announced
    ],
)
def test_bad_downloads_install_nothing(
    store: RuntimeStore, overrides: dict[str, object], code: str
) -> None:
    body = _jre()

    with pytest.raises(UnavailableError) as error:
        store.install(_package(body, **overrides), _client(GitHub(body)))

    assert error.value.code == code
    assert store.list() == []
    assert [path.name for path in store.directory.iterdir()] == [".downloads"]


def test_shorter_download_fails_the_checksum(store: RuntimeStore) -> None:
    body = _jre()
    package = _package(body, size=len(body) + 10)

    with pytest.raises(UnavailableError) as error:
        store.install(package, _client(GitHub(body)))
    assert error.value.code == "checksum_mismatch"


@pytest.mark.parametrize(
    "location",
    [
        "https://evil.example/jre.zip",
        "http://release-assets.githubusercontent.com/x",
        "https://github.com.evil.example/x",
    ],
)
def test_untrusted_redirects_are_refused(store: RuntimeStore, location: str) -> None:
    body = _jre()
    github = GitHub(body)
    github.redirect_to = location

    with pytest.raises(UnavailableError) as error:
        store.install(_package(body), _client(github))

    assert error.value.code == "package_invalid"
    assert github.requests == [GITHUB_URL]


def test_untrusted_package_url_is_refused(store: RuntimeStore) -> None:
    body = _jre()

    with pytest.raises(UnavailableError):
        store.install(_package(body, url="https://evil.example/jre.zip"), _client(GitHub(body)))


def test_unreachable_download(store: RuntimeStore) -> None:
    def offline(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("offline", request=request)

    client = build_http_client(transport=httpx2.MockTransport(offline))
    with pytest.raises(UnavailableError) as error:
        store.install(_package(_jre()), client)
    assert error.value.code == "source_unreachable"


@pytest.mark.parametrize(
    "body",
    [
        _zip({"../evil.txt": b"x", "jre/bin/java.exe": b"MZ"}),
        _zip({"jre/bin/../../../evil.txt": b"x"}),
        _zip({"C:/Windows/evil.txt": b"x"}),
        _zip({"jre/bin/java.exe": b"MZ"}, symlink="jre/link"),
        _zip({"a/bin/java.exe": b"MZ", "b/release": RELEASE_21.encode()}),  # two roots
        _zip({"jre/bin/java.exe": b"MZ"}),  # no release file
        _jre(release='JAVA_VERSION="17.0.1"\n'),  # wrong major
        b"not a zip at all",
    ],
)
def test_unsafe_or_unexpected_archives(store: RuntimeStore, tmp_path: Path, body: bytes) -> None:
    with pytest.raises(UnavailableError) as error:
        store.install(_package(body), _client(GitHub(body)))

    assert error.value.code == "package_invalid"
    assert store.list() == []
    assert not (tmp_path / "evil.txt").exists()
    assert [path.name for path in store.directory.iterdir()] == [".downloads"]


def test_zip_bomb_is_refused(store: RuntimeStore, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("minecontrol.services.java_runtimes.MAX_EXTRACTED_BYTES", 500)
    body = _jre()

    with pytest.raises(UnavailableError, match="too large"):
        store.install(_package(body), _client(GitHub(body)))


def test_not_enough_disk_space(store: RuntimeStore) -> None:
    body = _jre()
    github = GitHub(body)

    with pytest.raises(RuleViolationError) as error:
        store.install(_package(body), _client(github), disk_free=lambda _: len(body))

    assert error.value.code == "not_enough_space"
    assert github.requests == []


def test_cancelled_download_leaves_nothing(store: RuntimeStore) -> None:
    body = _jre()
    cancel = threading.Event()
    cancel.set()

    with pytest.raises(InstallCancelledError):
        store.install(_package(body), _client(GitHub(body)), cancel=cancel)
    assert store.list() == []


# --------------------------------------------------------------------------- store


def test_list_ignores_damaged_and_foreign_folders(store: RuntimeStore) -> None:
    body = _jre()
    runtime = store.install(_package(body), _client(GitHub(body)))
    (store.directory / "random-folder").mkdir()
    (store.directory / ".staging-abc").mkdir()
    damaged = store.install(_package(body, release_name="jdk-21.0.12+7"), _client(GitHub(body)))
    (damaged.home / "bin" / "java.exe").unlink()

    assert [item.id for item in store.list()] == [runtime.id]


def test_get_and_remove(store: RuntimeStore) -> None:
    body = _jre()
    runtime = store.install(_package(body), _client(GitHub(body)))

    assert store.get(runtime.id) == runtime
    store.remove(runtime.id)

    assert store.list() == []
    assert [path.name for path in store.directory.iterdir()] == [".downloads"]


@pytest.mark.parametrize("bad_id", ["missing", "../etc", "", "CON", "a/b"])
def test_unknown_runtimes(store: RuntimeStore, bad_id: str) -> None:
    with pytest.raises(NotFoundError) as error:
        store.get(bad_id)
    assert error.value.code == "runtime_not_found"


def test_cleanup_removes_leftovers(store: RuntimeStore) -> None:
    body = _jre()
    runtime = store.install(_package(body), _client(GitHub(body)))
    for name in (".staging-1", ".trash-2", ".downloads"):
        (store.directory / name).mkdir(exist_ok=True)

    store.cleanup()

    assert [path.name for path in store.directory.iterdir()] == [runtime.id]


# --------------------------------------------------------------------------- background jobs


def _wait(installer: JavaInstaller, job_id: str) -> None:
    deadline = time.monotonic() + 10
    while not installer.get(job_id).finished:
        assert time.monotonic() < deadline, "installation did not finish"
        time.sleep(0.01)


def test_background_install(store: RuntimeStore) -> None:
    body = _jre()
    installer = JavaInstaller(store, _client(GitHub(body)), lambda major: _package(body))
    try:
        job = installer.start(21)
        _wait(installer, job.id)
        done = installer.get(job.id)
    finally:
        installer.shutdown()

    assert done.phase is InstallPhase.DONE
    assert done.runtime_id == "temurin-jdk-21.0.13.1_2-x64"
    assert done.downloaded_bytes == done.total_bytes == len(body)
    assert installer.list() == [done]


def test_same_major_joins_the_running_job(store: RuntimeStore) -> None:
    body = _jre()
    github = GitHub(body)
    github.gate = threading.Event()
    installer = JavaInstaller(store, _client(github), lambda major: _package(body))
    try:
        first = installer.start(21)
        second = installer.start(21)
        github.gate.set()
        _wait(installer, first.id)
    finally:
        installer.shutdown()

    assert second.id == first.id


def test_failures_are_reported(store: RuntimeStore) -> None:
    def missing(major: int) -> JavaPackage:
        raise NotFoundError("java_not_available", "No Temurin runtime for this Java version.")

    installer = JavaInstaller(store, _client(GitHub(b"")), missing)
    try:
        job = installer.start(16)
        _wait(installer, job.id)
    finally:
        installer.shutdown()

    failed = installer.get(job.id)
    assert failed.phase is InstallPhase.FAILED
    assert failed.error_code == "java_not_available"


def test_cancel_a_running_install(store: RuntimeStore) -> None:
    body = _jre()
    github = GitHub(body)
    github.gate = threading.Event()
    installer = JavaInstaller(store, _client(github), lambda major: _package(body))
    try:
        job = installer.start(21)
        installer.cancel(job.id)
        github.gate.set()
        _wait(installer, job.id)
    finally:
        installer.shutdown()

    assert installer.get(job.id).phase is InstallPhase.CANCELLED
    assert store.list() == []


def test_unknown_job(store: RuntimeStore) -> None:
    installer = JavaInstaller(store, _client(GitHub(b"")), lambda major: _package(b""))
    try:
        with pytest.raises(NotFoundError):
            installer.get("nope")
    finally:
        installer.shutdown()


def test_rename_retries_while_an_antivirus_holds_the_files(
    store: RuntimeStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("minecontrol.services.java_runtimes.RENAME_DELAY_SECONDS", 0)
    original = Path.rename
    failures = iter([True, True, False])

    def flaky(self: Path, target: Path) -> Path:
        if next(failures, False):
            raise PermissionError(5, "Access is denied")
        return original(self, target)

    monkeypatch.setattr(Path, "rename", flaky)
    body = _jre()

    assert store.install(_package(body), _client(GitHub(body))).major == 21


def test_runtime_in_use_cannot_be_removed(
    store: RuntimeStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = _jre()
    runtime = store.install(_package(body), _client(GitHub(body)))
    monkeypatch.setattr("minecontrol.services.java_runtimes.RENAME_DELAY_SECONDS", 0)

    def locked(self: Path, target: Path) -> Path:
        raise PermissionError(5, "Access is denied")

    monkeypatch.setattr(Path, "rename", locked)
    with pytest.raises(ConflictError) as error:
        store.remove(runtime.id)

    assert error.value.code == "runtime_in_use"
    monkeypatch.undo()
    assert store.get(runtime.id) == runtime
