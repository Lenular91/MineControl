import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_plugins import _jar
from test_server_create_api import Setup, _create, _events, _wait

from minecontrol.services.mods import FABRIC_MODS, MAX_NESTED_BYTES, read_mod
from minecontrol.services.plugins import PluginProblem, list_plugins


def _mod(mod_id: str, **fields: Any) -> str:
    return json.dumps({"schemaVersion": 1, "id": mod_id, "version": "1.0.0", **fields})


def _nested(mod_id: str, **fields: Any) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("fabric.mod.json", _mod(mod_id, **fields))
    return buffer.getvalue()


SODIUM = _mod(
    "lithium",
    name="Lithium",
    version="0.15.1+mc1.21.4",
    description="No-compromises game logic optimization.",
    authors=["jellysquid3", {"name": "2No2Name", "contact": {}}],
    contact={"homepage": "https://modrinth.com/mod/lithium"},
    environment="*",
    depends={"fabricloader": ">=0.16", "minecraft": "1.21.4", "java": ">=21"},
    recommends={"modmenu": "*"},
)

FABRIC_API: dict[str, str | bytes] = {
    "fabric.mod.json": _mod(
        "fabric-api",
        name="Fabric API",
        provides=["fabric"],
        jars=[
            {"file": "META-INF/jars/fabric-api-base.jar"},
            {"file": "META-INF/jars/fabric-networking-api-v1.jar"},
            {"file": "META-INF/jars/missing.jar"},
        ],
    ),
    "META-INF/jars/fabric-api-base.jar": _nested("fabric-api-base"),
    "META-INF/jars/fabric-networking-api-v1.jar": _nested(
        "fabric-networking-api-v1", provides=["fabric-networking-v0"]
    ),
}


# --------------------------------------------------------------------------- fabric.mod.json


def test_fabric_mod_json_is_read(tmp_path: Path) -> None:
    info = read_mod(_jar(tmp_path / "lithium.jar", {"fabric.mod.json": SODIUM}))

    assert (info.mod_id, info.name, info.version) == ("lithium", "Lithium", "0.15.1+mc1.21.4")
    assert info.authors == ["jellysquid3", "2No2Name"]
    assert info.website == "https://modrinth.com/mod/lithium"
    assert info.depend == ["fabricloader", "minecraft", "java"]
    assert info.soft_depend == ["modmenu"]
    assert not info.client_only
    assert info.problem is None


def test_nested_mods_are_provided(tmp_path: Path) -> None:
    info = read_mod(_jar(tmp_path / "fabric-api.jar", FABRIC_API))

    assert info.mod_id == "fabric-api"
    assert info.provides == [
        "fabric",
        "fabric-api-base",
        "fabric-networking-api-v1",
        "fabric-networking-v0",
    ]


def test_a_client_only_mod(tmp_path: Path) -> None:
    info = read_mod(
        _jar(tmp_path / "minimap.jar", {"fabric.mod.json": _mod("minimap", environment="client")})
    )

    assert info.client_only
    assert info.name == "minimap"  # no name: the id


@pytest.mark.parametrize(
    ("entries", "problem"),
    [
        ({"META-INF/neoforge.mods.toml": "x"}, PluginProblem.OTHER_LOADER),
        ({"META-INF/mods.toml": "x"}, PluginProblem.OTHER_LOADER),
        ({"quilt.mod.json": "{}"}, PluginProblem.OTHER_LOADER),
        ({"com/example/Library.class": b"x"}, PluginProblem.NO_DESCRIPTOR),
        ({"fabric.mod.json": "{not json"}, PluginProblem.INVALID_DESCRIPTOR),
        ({"fabric.mod.json": '{"name": "no id"}'}, PluginProblem.INVALID_DESCRIPTOR),
        ({"fabric.mod.json": "[1, 2]"}, PluginProblem.INVALID_DESCRIPTOR),
    ],
)
def test_jars_that_are_not_fabric_mods(
    tmp_path: Path, entries: dict[str, str | bytes], problem: PluginProblem
) -> None:
    assert read_mod(_jar(tmp_path / "x.jar", entries)).problem is problem


def test_a_file_that_is_not_a_jar(tmp_path: Path) -> None:
    path = tmp_path / "broken.jar"
    path.write_bytes(b"not a zip")

    assert read_mod(path).problem is PluginProblem.INVALID_JAR


def test_a_huge_nested_jar_is_not_read(tmp_path: Path) -> None:
    jar = _jar(
        tmp_path / "big.jar",
        {
            "fabric.mod.json": _mod("big", jars=[{"file": "META-INF/jars/huge.jar"}]),
            "META-INF/jars/huge.jar": b"\0" * (MAX_NESTED_BYTES + 1),
        },
    )

    assert read_mod(jar).provides == []


def test_dependencies_count_ids_nested_jars_and_the_server_itself(tmp_path: Path) -> None:
    mods = tmp_path / "mods"
    _jar(mods / "fabric-api.jar", FABRIC_API)
    _jar(
        mods / "needs-modules.jar",
        {
            "fabric.mod.json": _mod(
                "needs", depends={"fabric-networking-api-v1": "*", "minecraft": "*"}
            )
        },
    )
    _jar(
        mods / "needs-missing.jar",
        {"fabric.mod.json": _mod("other", depends={"cloth-config": "*"})},
    )
    _jar(mods / "lithium-old.jar", {"fabric.mod.json": SODIUM})
    _jar(mods / "lithium-new.jar", {"fabric.mod.json": SODIUM})

    items = {item.file_name: item for item in list_plugins(tmp_path, FABRIC_MODS)}

    assert items["needs-modules.jar"].missing_dependencies == []
    assert items["needs-missing.jar"].missing_dependencies == ["cloth-config"]
    assert items["lithium-old.jar"].duplicate and items["lithium-new.jar"].duplicate
    assert not items["fabric-api.jar"].duplicate


# --------------------------------------------------------------------------- API


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def fabric(client: TestClient, setup: Setup) -> dict[str, Any]:
    created: dict[str, Any] = _create(client, software="fabric", name="Fabric").json()
    _wait(client, created["id"])
    mods = setup.servers_dir / created["id"] / "mods"
    _jar(mods / "fabric-api.jar", FABRIC_API)
    _jar(mods / "lithium.jar", {"fabric.mod.json": SODIUM})
    _jar(
        mods / "needs.jar",
        {"fabric.mod.json": _mod("needs", depends={"fabric-api-base": "*"})},
    )
    return created


def _url(server: dict[str, Any]) -> str:
    return f"/api/v1/servers/{server['id']}/mods"


def test_api_lists_the_mods(client: TestClient, fabric: dict[str, Any]) -> None:
    body = client.get(_url(fabric)).json()

    assert body["supported"]
    assert [item["file_name"] for item in body["items"]] == [
        "fabric-api.jar",
        "lithium.jar",
        "needs.jar",
    ]
    lithium = body["items"][1]
    assert (lithium["mod_id"], lithium["name"], lithium["client_only"]) == (
        "lithium",
        "Lithium",
        False,
    )


def test_disabling_fabric_api_shows_what_needs_it(
    client: TestClient, setup: Setup, fabric: dict[str, Any]
) -> None:
    response = client.put(
        f"{_url(fabric)}/state", json={"file_name": "fabric-api.jar", "enabled": False}
    )

    assert response.status_code == 200
    items = {item["file_name"]: item for item in response.json()["items"]}
    assert items["needs.jar"]["missing_dependencies"] == ["fabric-api-base"]
    assert (setup.servers_dir / fabric["id"] / "mods" / "fabric-api.jar.disabled").is_file()
    assert _events(client)[0] == "mods.disabled"


def test_delete_a_mod_keeps_its_settings(
    client: TestClient, setup: Setup, fabric: dict[str, Any]
) -> None:
    config = setup.servers_dir / fabric["id"] / "config"
    config.mkdir()
    (config / "lithium.properties").write_text("x=1\n")

    wrong = client.delete(_url(fabric), params={"file": "lithium.jar", "confirm": "x"})
    right = client.delete(_url(fabric), params={"file": "lithium.jar", "confirm": "lithium.jar"})

    assert wrong.json()["error"]["code"] == "confirmation_mismatch"
    assert right.status_code == 200
    assert not (setup.servers_dir / fabric["id"] / "mods" / "lithium.jar").exists()
    assert (config / "lithium.properties").is_file()
    assert _events(client)[0] == "mods.deleted"


@pytest.mark.parametrize(
    ("file_name", "status", "code"),
    [
        ("../server.jar", 422, "invalid_path"),
        ("notes.txt", 422, "not_a_mod"),
        ("Missing.jar", 404, "mod_not_found"),
    ],
)
def test_change_errors(
    client: TestClient, fabric: dict[str, Any], file_name: str, status: int, code: str
) -> None:
    response = client.put(f"{_url(fabric)}/state", json={"file_name": file_name, "enabled": False})

    assert response.status_code == status
    assert response.json()["error"]["code"] == code


@pytest.mark.parametrize("software", ["vanilla", "paper"])
def test_only_fabric_has_mods(client: TestClient, setup: Setup, software: str) -> None:
    created = _create(client, software=software, name=software).json()
    _wait(client, created["id"])

    listing = client.get(_url(created)).json()
    change = client.put(f"{_url(created)}/state", json={"file_name": "a.jar", "enabled": False})

    assert (listing["supported"], listing["items"]) == (False, [])
    assert change.json()["error"]["code"] == "mods_not_supported"


def test_a_fabric_server_has_no_plugins(client: TestClient, fabric: dict[str, Any]) -> None:
    body = client.get(f"/api/v1/servers/{fabric['id']}/plugins").json()

    assert body["supported"] is False
