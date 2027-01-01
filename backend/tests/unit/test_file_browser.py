import os
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from minecontrol.services.errors import ServiceError
from minecontrol.services.file_browser import (
    MAX_ENTRIES,
    MAX_TEXT_BYTES,
    EntryKind,
    TextEncoding,
    list_directory,
    locate,
    read_text,
    readable_file,
    regular_file,
)
from support.links import link
from support.servers import Setup, _create, _wait


def _tree(root: Path, files: dict[str, bytes]) -> None:
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


@pytest.fixture
def server(tmp_path: Path) -> Path:
    directory = tmp_path / "server"
    _tree(
        directory,
        {
            "server.properties": b"pvp=true\n",
            "Banned-players.json": b"[]",
            "world/level.dat": b"\x1f\x8b\x00binary",
            "world/region/r.0.0.mca": b"\x00" * 10,
            "config/paper-global.yml": "a: café\r\nb: 2\r\n".encode(),
            "logs/latest.log": b"[10:00:00] Done\n",
        },
    )
    return directory


def _add_junction(directory: Path) -> None:
    outside = directory.parent / "outside"
    _tree(outside, {"secret.txt": b"secret"})
    link(outside, directory / "junction")


def _code(call: Any, *args: Any) -> str:
    with pytest.raises(ServiceError) as caught:
        call(*args)
    return caught.value.code


# --------------------------------------------------------------------------- paths


@pytest.mark.parametrize(
    "relative",
    [
        "..",
        "../outside/secret.txt",
        "world/../../outside",
        "/server.properties",
        "world/",
        "C:/Windows",
        "C:",
        "world\\level.dat",
        "\\\\server\\share",
        "server.properties:stream",
        "CON",
        "world/nul.txt",
        "aux.",
        "trailing ",
        "a//b",
        ".",
        "x" * 1001,
    ],
)
def test_unsafe_paths_are_refused(server: Path, relative: str) -> None:
    assert _code(locate, server, relative) == "invalid_path"


def test_links_and_junctions_are_never_followed(server: Path) -> None:
    _add_junction(server)
    assert _code(regular_file, server, "junction") == "link_not_followed"
    assert _code(locate, server, "junction") == "link_not_followed"
    assert _code(locate, server, "junction/secret.txt") == "link_not_followed"
    assert _code(read_text, server, "junction/secret.txt") == "link_not_followed"
    assert _code(list_directory, server, "junction") == "link_not_followed"


def test_a_junction_inside_the_folder_is_not_followed_either(server: Path) -> None:
    link(server / "world", server / "inner")

    assert _code(list_directory, server, "inner") == "link_not_followed"


def test_a_missing_server_folder(tmp_path: Path) -> None:
    assert _code(list_directory, tmp_path / "missing", "") == "server_not_installed"


# --------------------------------------------------------------------------- list


def test_list_puts_folders_first_and_shows_links(server: Path) -> None:
    _add_junction(server)
    listing = list_directory(server, "")

    assert [(entry.name, entry.kind) for entry in listing.entries] == [
        ("config", EntryKind.DIRECTORY),
        ("logs", EntryKind.DIRECTORY),
        ("world", EntryKind.DIRECTORY),
        ("Banned-players.json", EntryKind.FILE),
        ("junction", EntryKind.LINK),
        ("server.properties", EntryKind.FILE),
    ]
    files = {entry.name: entry for entry in listing.entries}
    assert files["server.properties"].size == 9
    assert files["server.properties"].text
    assert files["junction"].size is None
    assert not listing.truncated


def test_list_a_sub_folder(server: Path) -> None:
    listing = list_directory(server, "world")

    assert [entry.path for entry in listing.entries] == ["world/region", "world/level.dat"]
    assert not listing.entries[1].text


def test_list_errors(server: Path) -> None:
    assert _code(list_directory, server, "plugins") == "file_not_found"
    assert _code(list_directory, server, "server.properties") == "not_a_directory"


def test_a_huge_folder_is_truncated(server: Path) -> None:
    big = server / "big"
    big.mkdir()
    for index in range(MAX_ENTRIES + 3):
        (big / f"{index}.txt").touch()

    listing = list_directory(server, "big")

    assert len(listing.entries) == MAX_ENTRIES
    assert listing.truncated


# --------------------------------------------------------------------------- read


def test_read_text_keeps_how_to_write_it_back(server: Path) -> None:
    text = read_text(server, "config/paper-global.yml")

    assert text.content == "a: café\nb: 2\n"
    assert text.encoding is TextEncoding.UTF8
    assert text.crlf
    assert text.size == len("a: café\r\nb: 2\r\n".encode())
    stat = (server / "config/paper-global.yml").stat()
    assert text.version == f"{stat.st_mtime_ns}-{stat.st_size}"


def test_read_latin1_and_bom(server: Path) -> None:
    (server / "old.properties").write_bytes("motd=Caf\xe9\n".encode("latin-1"))
    (server / "bom.json").write_bytes(b"\xef\xbb\xbf{}\n")

    old = read_text(server, "old.properties")
    bom = read_text(server, "bom.json")

    assert (old.content, old.encoding, old.crlf) == ("motd=Café\n", TextEncoding.LATIN1, False)
    assert (bom.content, bom.encoding) == ("{}\n", TextEncoding.UTF8_BOM)


def test_read_errors(server: Path) -> None:
    (server / "big.log").write_bytes(b"a" * (MAX_TEXT_BYTES + 1))

    assert _code(read_text, server, "world/level.dat") == "file_not_text"
    assert _code(read_text, server, "big.log") == "file_too_large"
    assert _code(read_text, server, "world") == "not_a_file"
    assert _code(read_text, server, "") == "not_a_file"
    assert _code(read_text, server, "missing.txt") == "file_not_found"


@pytest.mark.skipif(sys.platform != "win32", reason="Linux never refuses to share a file")
def test_a_file_held_by_another_program(server: Path) -> None:
    import _winapi

    # A file opened without sharing, as another program may do.
    path = server / "world" / "session.lock"
    create_always = 2
    handle = _winapi.CreateFile(str(path), _winapi.GENERIC_WRITE, 0, 0, create_always, 0, 0)
    try:
        assert _code(read_text, server, "world/session.lock") == "server_files_in_use"
        assert _code(readable_file, server, "world/session.lock") == "server_files_in_use"
    finally:
        _winapi.CloseHandle(handle)


# --------------------------------------------------------------------------- API


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def installed(client: TestClient, setup: Setup) -> dict[str, Any]:
    created: dict[str, Any] = _create(client).json()
    _wait(client, created["id"])
    _tree(
        setup.servers_dir / created["id"],
        {"config/a.yml": b"x: 1\n", "page.html": b"<script>alert(1)</script>"},
    )
    return created


def test_api_lists_reads_and_downloads(client: TestClient, installed: dict[str, Any]) -> None:
    base = f"/api/v1/servers/{installed['id']}/files"

    root = client.get(base)
    config = client.get(base, params={"path": "config"})
    content = client.get(f"{base}/content", params={"path": "config/a.yml"})
    download = client.get(f"{base}/download", params={"path": "page.html"})

    assert root.status_code == 200
    names = [entry["name"] for entry in root.json()["entries"]]
    assert names[0] == "config"
    assert {"server.jar", "server.properties", "page.html"} <= set(names)
    assert config.json()["entries"][0]["path"] == "config/a.yml"
    assert content.json()["content"] == "x: 1\n"
    assert content.json()["encoding"] == "utf-8"
    assert download.status_code == 200
    assert download.content == b"<script>alert(1)</script>"
    assert download.headers["content-type"] == "application/octet-stream"
    assert download.headers["content-disposition"].startswith("attachment")
    assert download.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    ("suffix", "params", "status", "code"),
    [
        ("", {"path": "../.."}, 422, "invalid_path"),
        ("/content", {"path": "server.jar"}, 422, "file_not_text"),
        ("/content", {}, 422, "validation_error"),
        ("/download", {"path": "config"}, 422, "not_a_file"),
        ("/download", {"path": "C:/Windows/win.ini"}, 422, "invalid_path"),
        ("", {"path": "nothing"}, 404, "file_not_found"),
    ],
)
def test_api_errors(
    client: TestClient,
    installed: dict[str, Any],
    suffix: str,
    params: dict[str, str],
    status: int,
    code: str,
) -> None:
    response = client.get(f"/api/v1/servers/{installed['id']}/files{suffix}", params=params)

    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_api_unknown_server(client: TestClient, setup: Setup) -> None:
    response = client.get(f"/api/v1/servers/{'0' * 32}/files")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "server_not_found"


@pytest.mark.skipif(sys.platform != "win32", reason="Linux never refuses to share a file")
def test_a_locked_range_is_reported(server: Path) -> None:
    import msvcrt

    # Minecraft locks session.lock with FileChannel.lock: a byte-range lock.
    with (server / "world" / "session.lock").open("wb") as file:
        file.write(b"x")
        file.flush()
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            assert _code(readable_file, server, "world/session.lock") == "server_files_in_use"
        finally:
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)


def test_os_scandir_reports_junctions() -> None:
    # The listing relies on DirEntry.is_junction (Python 3.12+).
    assert hasattr(os.DirEntry, "is_junction")
