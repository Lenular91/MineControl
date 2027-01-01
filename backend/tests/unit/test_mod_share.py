"""The mods to give the players (services/mod_share.py, ADR 0037)."""

from pathlib import Path
from typing import Any

from minecontrol.db.models import ServerSoftware
from minecontrol.services.mod_share import ShareSource, share_view
from minecontrol.services.plugin_catalog import PlayersSide
from minecontrol.services.remote import RemoteJson
from support.mod_share import Modrinth, _players_pack, sha512, write_jar
from support.mod_share import modrinth as modrinth
from support.mod_share import remote as remote


def view(server_dir: Path, remote: RemoteJson, pack: Path | None = None) -> Any:
    return share_view(
        server_dir,
        ServerSoftware.FABRIC,
        minecraft="1.21.4",
        loader_version="0.16.10",
        remote=remote,
        pack=pack,
    )


def test_required_mod_is_locked(tmp_path: Path, modrinth: Modrinth, remote: RemoteJson) -> None:
    jar = write_jar(tmp_path / "server" / "mods", "jei.jar", "jei")
    modrinth.add(jar, "u6dRKJwZ", "Just Enough Items", "required", "required")

    shared = view(tmp_path / "server", remote)

    assert shared.modrinth_reachable
    [item] = shared.items
    assert (item.name, item.source, item.side) == (
        "Just Enough Items",
        ShareSource.MODRINTH,
        PlayersSide.REQUIRED,
    )
    assert item.included and item.locked
    assert item.url is not None and item.url.startswith("https://cdn.modrinth.com/")
    assert item.sha512 == sha512(jar)


def test_server_only_mod_is_left_out(
    tmp_path: Path, modrinth: Modrinth, remote: RemoteJson
) -> None:
    jar = write_jar(tmp_path / "server" / "mods", "lithium.jar", "lithium")
    modrinth.add(jar, "gvQqBUqZ", "Lithium", "unsupported", "required")

    [item] = view(tmp_path / "server", remote).items

    assert item.side is PlayersSide.SERVER_ONLY
    assert not item.included and not item.locked


def test_optional_mod_can_be_unchecked(
    tmp_path: Path, modrinth: Modrinth, remote: RemoteJson
) -> None:
    jar = write_jar(tmp_path / "server" / "mods", "map.jar", "map")
    modrinth.add(jar, "Map00001", "Map", "optional", "optional")

    [item] = view(tmp_path / "server", remote).items

    assert item.included and not item.locked


def test_disabled_jar_is_ignored(tmp_path: Path, remote: RemoteJson) -> None:
    mods = tmp_path / "server" / "mods"
    write_jar(mods, "a.jar", "a")
    write_jar(mods, "b.jar.disabled", "b")

    assert [item.file_name for item in view(tmp_path / "server", remote).items] == ["a.jar"]


def test_unknown_jar_is_joined(tmp_path: Path, remote: RemoteJson) -> None:
    write_jar(tmp_path / "server" / "mods", "mine.jar", "mine", name="My Mod")

    [item] = view(tmp_path / "server", remote).items

    assert (item.name, item.source, item.url) == ("My Mod", ShareSource.BY_HAND, None)
    assert item.included and not item.locked


def test_fabric_server_side_jar_is_left_out(tmp_path: Path, remote: RemoteJson) -> None:
    write_jar(tmp_path / "server" / "mods", "srv.jar", "srv", environment="server")

    [item] = view(tmp_path / "server", remote).items

    assert item.side is PlayersSide.SERVER_ONLY and not item.included


def test_modpack_players_files_are_added(tmp_path: Path, remote: RemoteJson) -> None:
    write_jar(tmp_path / "server" / "mods", "shared.jar", "shared")

    shared = view(tmp_path / "server", remote, _players_pack(tmp_path))

    by_name = {item.file_name: item for item in shared.items}
    assert set(by_name) == {"minimap.jar", "zoom.jar", "shared.jar"}
    assert by_name["minimap.jar"].source is ShareSource.PACK
    assert by_name["minimap.jar"].side is PlayersSide.PLAYERS_FIRST
    assert by_name["zoom.jar"].side is PlayersSide.OPTIONAL
    assert by_name["shared.jar"].source is ShareSource.BY_HAND  # the server's jar wins
    assert shared.overrides_bytes == 4


def test_modrinth_unreachable(tmp_path: Path, modrinth: Modrinth, remote: RemoteJson) -> None:
    jar = write_jar(tmp_path / "server" / "mods", "lithium.jar", "lithium")
    modrinth.add(jar, "gvQqBUqZ", "Lithium", "unsupported", "required")
    modrinth.down = True

    shared = view(tmp_path / "server", remote)

    assert not shared.modrinth_reachable
    assert all(item.included and not item.locked for item in shared.items)


def test_included_come_first(tmp_path: Path, modrinth: Modrinth, remote: RemoteJson) -> None:
    mods = tmp_path / "server" / "mods"
    modrinth.add(write_jar(mods, "a.jar", "a"), "Aaaaaaaa", "Alpha", "unsupported", "required")
    write_jar(mods, "z.jar", "z", name="Zeta")

    assert [item.name for item in view(tmp_path / "server", remote).items] == ["Zeta", "Alpha"]
