import stat
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from minecontrol.core.paths import DataLayout
from minecontrol.services.file_manager import UPLOADS_DIR, FileManager
from minecontrol.services.lifecycle import Lifecycle, ServerStatus, StatusView
from support.links import link
from support.servers import Setup, _create, _events, _wait


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def server(client: TestClient, setup: Setup) -> dict[str, Any]:
    created: dict[str, Any] = _create(client).json()
    _wait(client, created["id"])
    directory = setup.servers_dir / created["id"]
    for name, data in {
        "config/a.yml": b"a: 1\r\nb: 2\r\n",
        "old.properties": "motd=Caf\xe9\n".encode("latin-1"),
        "world/level.dat": b"\x1f\x8b",
        "world/region/r.0.0.mca": b"\x00",
        "plugins/Example.jar": b"PK",
    }.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return created


def _dir(setup: Setup, server: dict[str, Any]) -> Path:
    server_id: str = server["id"]
    return setup.servers_dir / server_id


def _base(server: dict[str, Any]) -> str:
    return f"/api/v1/servers/{server['id']}/files"


def _read(client: TestClient, server: dict[str, Any], path: str) -> dict[str, Any]:
    body: dict[str, Any] = client.get(f"{_base(server)}/content", params={"path": path}).json()
    return body


def _write(
    client: TestClient, server: dict[str, Any], path: str, content: str, version: str | None
) -> Any:
    return client.put(
        f"{_base(server)}/content",
        json={"path": path, "content": content, "base_version": version},
    )


def _code(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


def _status(monkeypatch: pytest.MonkeyPatch, status: ServerStatus) -> None:
    monkeypatch.setattr(Lifecycle, "status", lambda _self, _id: StatusView(status, None))


# --------------------------------------------------------------------------- text


def test_edit_keeps_line_endings_and_records_an_event(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    current = _read(client, server, "config/a.yml")

    response = _write(client, server, "config/a.yml", "a: 1\nb: 3\nc: é\n", current["version"])

    assert response.status_code == 200
    assert response.json()["content"] == "a: 1\nb: 3\nc: é\n"
    assert (
        _dir(setup, server) / "config/a.yml"
    ).read_bytes() == "a: 1\r\nb: 3\r\nc: é\r\n".encode()
    assert response.json()["version"] != current["version"]
    assert _events(client)[0] == "files.written"


def test_edit_keeps_latin1(client: TestClient, setup: Setup, server: dict[str, Any]) -> None:
    current = _read(client, server, "old.properties")

    saved = _write(client, server, "old.properties", "motd=Été\n", current["version"])
    refused = _write(client, server, "old.properties", "motd=🎮\n", saved.json()["version"])

    assert saved.status_code == 200
    assert (_dir(setup, server) / "old.properties").read_bytes() == "motd=Été\n".encode("latin-1")
    assert _code(refused) == "file_not_encodable"


def test_a_file_changed_since_it_was_read_is_not_overwritten(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    current = _read(client, server, "config/a.yml")
    (_dir(setup, server) / "config/a.yml").write_bytes(b"changed by the server, longer\n")

    response = _write(client, server, "config/a.yml", "mine\n", current["version"])

    assert response.status_code == 409
    assert _code(response) == "file_changed"
    assert (_dir(setup, server) / "config/a.yml").read_bytes() == b"changed by the server, longer\n"


def test_create_a_text_file(client: TestClient, setup: Setup, server: dict[str, Any]) -> None:
    created = _write(client, server, "config/new.yml", "x: 1\n", None)
    again = _write(client, server, "config/new.yml", "x: 2\n", None)
    nowhere = _write(client, server, "missing/new.yml", "x\n", None)

    assert created.status_code == 200
    assert (_dir(setup, server) / "config/new.yml").read_bytes() == b"x: 1\n"
    assert _code(again) == "file_exists"
    assert _code(nowhere) == "file_not_found"


@pytest.mark.parametrize("path", ["server.properties", "eula.txt", "Server.Jar", "EULA.TXT"])
def test_protected_files_are_never_written(
    client: TestClient, setup: Setup, server: dict[str, Any], path: str
) -> None:
    before = {p.name: p.read_bytes() for p in _dir(setup, server).iterdir() if p.is_file()}

    write = _write(client, server, path, "eula=true\n", None)
    delete = client.delete(_base(server), params={"path": path, "confirm": path})
    rename = client.post(f"{_base(server)}/rename", json={"path": path, "new_name": "x.txt"})
    upload = client.post(
        f"{_base(server)}/upload", params={"name": path, "overwrite": "true"}, content=b"x"
    )

    assert {_code(write), _code(delete), _code(rename), _code(upload)} == {"protected_file"}
    after = {p.name: p.read_bytes() for p in _dir(setup, server).iterdir() if p.is_file()}
    assert after == before


def test_a_nested_file_with_a_protected_name_is_allowed(
    client: TestClient, server: dict[str, Any]
) -> None:
    response = _write(client, server, "config/eula.txt", "not the real one\n", None)

    assert response.status_code == 200


def test_text_errors(client: TestClient, server: dict[str, Any]) -> None:
    assert _code(_write(client, server, "a.txt", "nul\x00", None)) == "file_not_text"
    assert _code(_write(client, server, "../a.txt", "x", None)) == "invalid_path"
    assert _code(_write(client, server, "config", "x", "1-1")) == "not_a_file"
    current = _read(client, server, "config/a.yml")
    big = _write(client, server, "config/a.yml", "é" * 600_000, current["version"])
    assert _code(big) == "file_too_large"


# --------------------------------------------------------------------------- worlds


def test_worlds_are_read_only_while_the_server_runs(
    client: TestClient, setup: Setup, server: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = _dir(setup, server)
    (directory / "server.properties").write_text(
        (directory / "server.properties").read_text() + "level-name=monde\n", encoding="ascii"
    )
    (directory / "monde_nether").mkdir()
    _status(monkeypatch, ServerStatus.RUNNING)

    refused = [
        _write(client, server, "world/notes.txt", "x", None),  # has a level.dat
        _write(client, server, "monde_nether/notes.txt", "x", None),  # level-name
        client.delete(_base(server), params={"path": "world", "confirm": "world"}),
        client.post(f"{_base(server)}/rename", json={"path": "world", "new_name": "w2"}),
        client.post(f"{_base(server)}/rename", json={"path": "plugins", "new_name": "World"}),
        client.post(f"{_base(server)}/folders", json={"path": "MONDE"}),
    ]
    allowed = _write(client, server, "config/b.yml", "x: 1\n", None)

    assert [_code(response) for response in refused] == ["world_in_use"] * len(refused)
    assert allowed.status_code == 200
    assert (directory / "world" / "level.dat").exists()


def test_worlds_can_be_changed_once_stopped(client: TestClient, server: dict[str, Any]) -> None:
    response = _write(client, server, "world/notes.txt", "x", None)

    assert response.status_code == 200


# --------------------------------------------------------------------------- folders, rename


def test_create_rename_and_errors(client: TestClient, setup: Setup, server: dict[str, Any]) -> None:
    base = _base(server)

    created = client.post(f"{base}/folders", json={"path": "plugins/Example"})
    exists = client.post(f"{base}/folders", json={"path": "plugins/Example"})
    orphan = client.post(f"{base}/folders", json={"path": "missing/x"})
    renamed = client.post(
        f"{base}/rename", json={"path": "plugins/Example.jar", "new_name": "Ex.jar"}
    )
    case = client.post(f"{base}/rename", json={"path": "plugins/Ex.jar", "new_name": "EX.jar"})
    taken = client.post(f"{base}/rename", json={"path": "plugins/EX.jar", "new_name": "Example"})
    unsafe = client.post(f"{base}/rename", json={"path": "plugins/EX.jar", "new_name": "../x.jar"})
    missing = client.post(f"{base}/rename", json={"path": "plugins/none", "new_name": "x"})

    assert created.status_code == 201
    assert [entry["name"] for entry in created.json()["entries"]] == ["Example", "Example.jar"]
    assert _code(exists) == "file_exists"
    assert _code(orphan) == "file_not_found"
    assert renamed.status_code == 200
    assert [entry["name"] for entry in case.json()["entries"]] == ["Example", "EX.jar"]
    assert _code(taken) == "file_exists"
    assert _code(unsafe) == "invalid_path"
    assert _code(missing) == "file_not_found"
    assert (_dir(setup, server) / "plugins" / "EX.jar").read_bytes() == b"PK"


def test_the_server_folder_itself_cannot_be_changed(
    client: TestClient, server: dict[str, Any]
) -> None:
    response = client.delete(_base(server), params={"path": "", "confirm": ""})

    assert _code(response) == "invalid_path"


# --------------------------------------------------------------------------- delete


def test_delete_needs_the_name(client: TestClient, setup: Setup, server: dict[str, Any]) -> None:
    base = _base(server)

    wrong = client.delete(base, params={"path": "plugins/Example.jar", "confirm": "example.jar"})
    right = client.delete(base, params={"path": "plugins/Example.jar", "confirm": "Example.jar"})

    assert _code(wrong) == "confirmation_mismatch"
    assert right.status_code == 200
    assert right.json()["entries"] == []
    assert not (_dir(setup, server) / "plugins" / "Example.jar").exists()
    assert _events(client)[0] == "files.deleted"


def test_deleting_a_folder_never_enters_a_junction(
    client: TestClient, setup: Setup, server: dict[str, Any], tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "precious.txt").write_bytes(b"keep me")
    directory = _dir(setup, server)
    link(outside, directory / "plugins" / "link")
    (directory / "plugins" / "readonly.yml").write_bytes(b"x")
    (directory / "plugins" / "readonly.yml").chmod(stat.S_IREAD)

    response = client.delete(_base(server), params={"path": "plugins", "confirm": "plugins"})

    assert response.status_code == 200
    assert not (directory / "plugins").exists()
    assert (outside / "precious.txt").read_bytes() == b"keep me"


def test_a_junction_cannot_be_targeted(
    client: TestClient, setup: Setup, server: dict[str, Any], tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    link(outside, _dir(setup, server) / "link")

    response = client.delete(_base(server), params={"path": "link", "confirm": "link"})

    assert _code(response) == "link_not_followed"
    assert outside.exists()


# --------------------------------------------------------------------------- upload


def test_upload_a_file(client: TestClient, setup: Setup, server: dict[str, Any]) -> None:
    base = _base(server)

    created = client.post(
        f"{base}/upload", params={"folder": "plugins", "name": "New.jar"}, content=b"jar bytes"
    )
    again = client.post(
        f"{base}/upload", params={"folder": "plugins", "name": "New.jar"}, content=b"other"
    )
    replaced = client.post(
        f"{base}/upload",
        params={"folder": "plugins", "name": "New.jar", "overwrite": "true"},
        content=b"v2",
    )

    assert created.status_code == 201
    assert "New.jar" in [entry["name"] for entry in created.json()["entries"]]
    assert _code(again) == "file_exists"
    assert replaced.status_code == 201
    assert (_dir(setup, server) / "plugins" / "New.jar").read_bytes() == b"v2"
    assert _events(client)[0] == "files.uploaded"
    assert list((setup.servers_dir.parent / "cache" / UPLOADS_DIR).iterdir()) == []


def test_upload_errors(
    client: TestClient, setup: Setup, server: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    base = _base(server)
    monkeypatch.setattr("minecontrol.api.v1.files.MAX_UPLOAD_BYTES", 4)

    too_big = client.post(f"{base}/upload", params={"name": "big.bin"}, content=b"12345")
    no_folder = client.post(f"{base}/upload", params={"folder": "nope", "name": "a"}, content=b"")
    a_folder = client.post(f"{base}/upload", params={"name": "plugins", "overwrite": "true"})
    unsafe = client.post(f"{base}/upload", params={"name": "a:b"}, content=b"x")

    assert _code(too_big) == "file_too_large"
    assert not (_dir(setup, server) / "big.bin").exists()
    assert _code(no_folder) == "file_not_found"
    assert _code(a_folder) == "not_a_file"
    assert _code(unsafe) == "invalid_path"
    assert list((setup.servers_dir.parent / "cache" / UPLOADS_DIR).iterdir()) == []


def test_cleanup_removes_uploads_cut_short(tmp_path: Path) -> None:
    layout = DataLayout(tmp_path)
    leftover = layout.cache_dir / UPLOADS_DIR / "x.partial"
    leftover.parent.mkdir(parents=True)
    leftover.write_bytes(b"half")

    FileManager.cleanup(layout)

    assert not leftover.parent.exists()


# --------------------------------------------------------------------------- locks


def test_nothing_changes_during_a_backup(
    client: TestClient, setup: Setup, server: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    app: Any = client.app
    monkeypatch.setattr(app.state.backups, "busy", lambda _id: True)

    write = _write(client, server, "config/c.yml", "x", None)
    delete = client.delete(_base(server), params={"path": "plugins", "confirm": "plugins"})
    upload = client.post(f"{_base(server)}/upload", params={"name": "u.txt"}, content=b"x")

    assert {_code(write), _code(delete), _code(upload)} == {"backup_running"}
    assert (_dir(setup, server) / "plugins").exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Linux never refuses to share a file")
def test_a_file_in_use_is_reported(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    path = _dir(setup, server) / "plugins" / "Example.jar"
    with path.open("rb"):  # Windows refuses to delete an open file
        response = client.delete(
            _base(server), params={"path": "plugins/Example.jar", "confirm": "Example.jar"}
        )

    assert response.status_code == 409
    assert _code(response) == "server_files_in_use"
