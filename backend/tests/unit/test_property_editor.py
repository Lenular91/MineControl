from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_server_create_api import Setup, _create, _events, _wait

from minecontrol.services.errors import RuleViolationError
from minecontrol.services.lifecycle import Lifecycle, ServerStatus, StatusView
from minecontrol.services.property_editor import (
    KNOWN,
    PropertyKind,
    PropertyLock,
    read_view,
    validate_changes,
)
from minecontrol.services.server_properties import (
    MANAGED_KEYS,
    PROPERTIES_FILE,
    read_entries,
    update_properties,
)

# A file as written by Minecraft after a first start (abridged), with MineControl's keys.
GENERATED = """#Minecraft server properties
#Fri Dec 05 10:00:00 CET 2026
pvp=true
server-port=25565
view-distance=10
motd=A Minecraft Server
management-server-secret=abcdef
rcon.password=hunter2
level-seed=
my-plugin.flag=on
"""


# --------------------------------------------------------------------------- file


def test_read_entries_keeps_file_order_and_last_value(tmp_path: Path) -> None:
    path = tmp_path / PROPERTIES_FILE
    path.write_text("b=1\n# comment\na : 2\nb=3\nc\n", encoding="ascii")

    assert read_entries(path) == [("b", "3"), ("a", "2"), ("c", "")]
    assert read_entries(tmp_path / "missing") == []


def test_update_properties_removes_keys_and_keeps_the_rest(tmp_path: Path) -> None:
    path = tmp_path / PROPERTIES_FILE
    path.write_text("#head\na=1\nb=2\nb=3\nc=4\n", encoding="ascii")

    update_properties(tmp_path, {"c": "5", "d": "x y"}, remove=["b"])

    assert path.read_text(encoding="ascii") == "#head\na=1\nc=5\nd=x y\n"


# --------------------------------------------------------------------------- view


def test_read_view_types_locks_and_hides_secrets(tmp_path: Path) -> None:
    path = tmp_path / PROPERTIES_FILE
    path.write_text(GENERATED, encoding="ascii")

    view = read_view(read_entries(path), exists=True)

    assert view.generated
    entries = {entry.key: entry for entry in view.entries}
    assert [entry.key for entry in view.entries][:3] == ["pvp", "server-port", "view-distance"]
    assert entries["pvp"].spec is KNOWN["pvp"]
    assert entries["pvp"].lock is None
    assert entries["server-port"].lock is PropertyLock.MANAGED
    assert entries["management-server-secret"].lock is PropertyLock.MANAGED
    assert entries["rcon.password"].value is None
    assert entries["rcon.password"].has_value
    assert entries["level-seed"].has_value is False
    assert entries["my-plugin.flag"].spec is None
    assert entries["my-plugin.flag"].value == "on"


def test_a_file_with_only_managed_keys_is_not_generated_yet() -> None:
    view = read_view([(key, "1") for key in MANAGED_KEYS], exists=True)

    assert not view.generated
    assert all(entry.lock is PropertyLock.MANAGED for entry in view.entries)


def test_odd_key_names_are_shown_but_locked() -> None:
    view = read_view([("weird key\\=x", "1")], exists=True)

    assert view.entries[0].lock is PropertyLock.UNSUPPORTED_KEY


def test_every_known_integer_has_limits() -> None:
    for key, spec in KNOWN.items():
        if spec.kind is PropertyKind.INTEGER:
            assert spec.minimum is not None, key
            assert spec.maximum is not None, key
            assert spec.minimum <= spec.maximum, key
        assert key not in MANAGED_KEYS


# --------------------------------------------------------------------------- validation


@pytest.mark.parametrize(
    "changes",
    [
        {"pvp": "false", "view-distance": "32", "level-seed": "-123"},
        {"my-plugin.flag": "anything goes", "rcon.password": "s3cret"},
        {"network-compression-threshold": "-1", "motd-like": "Café §a"},
    ],
)
def test_valid_changes(changes: dict[str, str]) -> None:
    validate_changes(changes, [])


@pytest.mark.parametrize(
    ("changes", "remove", "code"),
    [
        ({"pvp": "yes"}, [], "invalid_property_value"),
        ({"pvp": "True"}, [], "invalid_property_value"),
        ({"view-distance": "1"}, [], "invalid_property_value"),
        ({"view-distance": "33"}, [], "invalid_property_value"),
        ({"view-distance": "ten"}, [], "invalid_property_value"),
        ({"view-distance": "99999999999"}, [], "invalid_property_value"),
        ({"rcon.port": "70000"}, [], "invalid_property_value"),
        ({"level-seed": "a\nb"}, [], "invalid_property_value"),
        ({"level-seed": "x" * 1001}, [], "invalid_property_value"),
        ({"server-port": "25570"}, [], "protected_property"),
        ({"motd": "hello"}, [], "protected_property"),
        ({"management-server-enabled": "false"}, [], "protected_property"),
        ({}, ["management-server-secret"], "protected_property"),
        ({"bad key": "1"}, [], "invalid_property_key"),
        ({"../x": "1"}, [], "invalid_property_key"),
        ({"a=b": "1"}, [], "invalid_property_key"),
        ({"#c": "1"}, [], "invalid_property_key"),
        ({"pvp": "true"}, ["pvp"], "invalid_property_key"),
        ({f"k{n}": "1" for n in range(201)}, [], "too_many_property_changes"),
    ],
)
def test_invalid_changes(changes: dict[str, str], remove: list[str], code: str) -> None:
    with pytest.raises(RuleViolationError) as caught:
        validate_changes(changes, remove)
    assert caught.value.code == code


# --------------------------------------------------------------------------- API


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def server(client: TestClient, setup: Setup) -> dict[str, Any]:
    created: dict[str, Any] = _create(client).json()
    _wait(client, created["id"])
    return created


def _path(setup: Setup, server_id: str) -> Path:
    return setup.servers_dir / server_id / PROPERTIES_FILE


def _status(monkeypatch: pytest.MonkeyPatch, status: ServerStatus) -> None:
    monkeypatch.setattr(Lifecycle, "status", lambda _self, _id: StatusView(status, None))


def test_read_after_install_has_only_managed_keys(
    client: TestClient, server: dict[str, Any]
) -> None:
    response = client.get(f"/api/v1/servers/{server['id']}/properties")

    assert response.status_code == 200
    body = response.json()
    assert (body["status"], body["exists"], body["generated"]) == ("stopped", True, False)
    assert {item["key"] for item in body["items"]} == set(MANAGED_KEYS)
    assert all(item["lock"] == "managed" for item in body["items"])


def test_read_a_generated_file(client: TestClient, setup: Setup, server: dict[str, Any]) -> None:
    _path(setup, server["id"]).write_text(GENERATED, encoding="ascii")

    body = client.get(f"/api/v1/servers/{server['id']}/properties").json()

    items = {item["key"]: item for item in body["items"]}
    assert body["generated"]
    assert items["view-distance"] == {
        "key": "view-distance",
        "value": "10",
        "has_value": True,
        "kind": "integer",
        "category": "world",
        "minimum": 2,
        "maximum": 32,
        "lock": None,
    }
    assert items["rcon.password"]["value"] is None
    assert "hunter2" not in str(body)
    assert items["my-plugin.flag"]["kind"] == "text"
    assert items["my-plugin.flag"]["category"] is None


def test_update_writes_removes_and_records_an_event(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    path = _path(setup, server["id"])
    path.write_text(GENERATED, encoding="ascii")

    response = client.put(
        f"/api/v1/servers/{server['id']}/properties",
        json={
            "changes": {"pvp": "false", "level-seed": "Café", "new-key": "1"},
            "remove": ["my-plugin.flag"],
        },
    )

    assert response.status_code == 200
    items = {item["key"]: item["value"] for item in response.json()["items"]}
    assert items["pvp"] == "false"
    assert items["level-seed"] == "Café"
    assert items["new-key"] == "1"
    assert "my-plugin.flag" not in items
    text = path.read_text(encoding="ascii")
    assert "level-seed=Caf\\u00E9" in text
    assert "#Minecraft server properties" in text  # comments kept
    assert "management-server-secret=abcdef" in text
    assert _events(client)[0] == "server.properties_updated"


def test_update_while_running_is_allowed(
    client: TestClient, setup: Setup, server: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    _status(monkeypatch, ServerStatus.RUNNING)

    response = client.put(
        f"/api/v1/servers/{server['id']}/properties", json={"changes": {"pvp": "false"}}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "running"
    assert "pvp=false" in _path(setup, server["id"]).read_text(encoding="ascii")


def test_update_while_starting_is_refused(
    client: TestClient, setup: Setup, server: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    _status(monkeypatch, ServerStatus.STARTING)
    before = _path(setup, server["id"]).read_bytes()

    response = client.put(
        f"/api/v1/servers/{server['id']}/properties", json={"changes": {"pvp": "false"}}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "server_starting"
    assert _path(setup, server["id"]).read_bytes() == before


def test_update_during_a_backup_is_refused(
    client: TestClient, server: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    app: Any = client.app
    monkeypatch.setattr(app.state.backups, "busy", lambda _id: True)

    response = client.put(
        f"/api/v1/servers/{server['id']}/properties", json={"changes": {"pvp": "false"}}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "backup_running"


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"changes": {"server-port": "1"}}, "protected_property"),
        ({"changes": {"pvp": "maybe"}}, "invalid_property_value"),
        ({"changes": {"": "1"}}, "validation_error"),
        ({"changes": {"a": "x" * 1001}}, "validation_error"),
        ({"remove": ["bad key"]}, "invalid_property_key"),
    ],
)
def test_invalid_updates_change_nothing(
    client: TestClient, setup: Setup, server: dict[str, Any], body: dict[str, Any], code: str
) -> None:
    before = _path(setup, server["id"]).read_bytes()

    response = client.put(f"/api/v1/servers/{server['id']}/properties", json=body)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == code
    assert _path(setup, server["id"]).read_bytes() == before


def test_unknown_server(client: TestClient, setup: Setup) -> None:
    missing = "0" * 32

    assert client.get(f"/api/v1/servers/{missing}/properties").status_code == 404
    assert client.put(f"/api/v1/servers/{missing}/properties", json={}).status_code == 404


def test_update_of_a_server_not_installed(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    directory = setup.servers_dir / server["id"]
    for child in directory.iterdir():
        child.unlink()
    directory.rmdir()

    response = client.put(
        f"/api/v1/servers/{server['id']}/properties", json={"changes": {"pvp": "false"}}
    )
    body = client.get(f"/api/v1/servers/{server['id']}/properties").json()

    assert response.json()["error"]["code"] == "server_not_installed"
    assert (body["exists"], body["items"]) == (False, [])
