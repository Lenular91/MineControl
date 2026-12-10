from pathlib import Path
from typing import Any

import httpx2
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_mod_install import FABRIC_API_ID, _mod_bytes, _zip
from test_mods import FABRIC_API
from test_performance_mods import Modrinth

from minecontrol.db.models import PregenState, Server, ServerSoftware, WorldPregen
from minecontrol.services.performance_mods import ADDON_CATALOGS, CHUNKY, install_addons
from minecontrol.services.plugin_catalog import PluginCatalog
from minecontrol.services.plugins import read_plugin
from minecontrol.services.pregen import (
    DEFAULT_RADIUS,
    RADII,
    estimated_bytes,
    parse_chunky,
    pregen_available,
)
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

# --------------------------------------------------------------------------- Chunky's console


def test_parse_running() -> None:
    line = (
        "[12:00:01] [Server thread/INFO]: [Chunky] Task running for minecraft:overworld. "
        "Processed: 1234 chunks (12.34%), ETA: 0:01:23, Rate: 150.2 cps, Current: 10, -5"
    )

    progress = parse_chunky(line)

    assert progress is not None
    assert (progress.chunks, progress.percent, progress.finished) == (1234, 12.34, False)


def test_parse_finished() -> None:
    line = (
        "[12:05:00 INFO]: [Chunky] Task finished for world. Processed: 63001 chunks (100.00%), "
        "Total time: 0:05:00"
    )

    progress = parse_chunky(line)

    assert progress is not None
    assert (progress.chunks, progress.percent, progress.finished) == (63001, 100.0, True)


def test_parse_thousands() -> None:
    progress = parse_chunky(
        "[Chunky] Task running for minecraft:overworld. Processed: 12,345 chunks (19.60%)"
    )

    assert progress is not None
    assert progress.chunks == 12345


def test_parse_french_locale() -> None:
    """As seen on a real server (Windows in French): a decimal comma."""
    line = (
        "[15:58:10] [Server thread/INFO]: [Chunky] Task running for minecraft:overworld. "
        "Processed: 2823 chunks (4,48%), ETA: 0:13:27, Rate: 74,5 cps, Current: 60, -18"
    )

    progress = parse_chunky(line)

    assert progress is not None
    assert (progress.chunks, progress.percent) == (2823, 4.48)


def test_parse_system_chat() -> None:
    """Minecraft 26.x prefixes the messages of commands with « System chat: »."""
    line = (
        "[16:28:11] [Server thread/INFO]: System chat: [Chunky] Task running for "
        "minecraft:overworld. Processed: 8541 chunks (13,56%), ETA: 0:04:29, Rate: 201,9 cps"
    )

    progress = parse_chunky(line)

    assert progress is not None
    assert (progress.chunks, progress.percent) == (8541, 13.56)


def test_parse_system_chat_from_a_thread() -> None:
    progress = parse_chunky(
        "[16:30:00] [Chunky-minecraft:overworld Thread/INFO]: System chat: [Chunky] Task "
        "finished for minecraft:overworld. Processed: 63001 chunks (100,00%), Total time: 0:05:00"
    )

    assert progress is not None
    assert progress.finished


def test_parse_french_thousands() -> None:
    progress = parse_chunky(
        "[Chunky] Task finished for minecraft:overworld. Processed: 63\u202f001 chunks (100,00%)"
    )

    assert progress is not None
    assert (progress.chunks, progress.percent, progress.finished) == (63001, 100.0, True)


@pytest.mark.parametrize(
    "line",
    [
        "[12:00:00] [Server thread/INFO]: <Bob> [Chunky] Task finished for x. "
        "Processed: 1 chunks (100.00%)",
        "[12:00:00] [Server thread/INFO]: Alex joined the game",
        "",
    ],
)
def test_other_lines_are_ignored(line: str) -> None:
    assert parse_chunky(line) is None


def test_radii_and_estimate() -> None:
    assert RADII == (1000, 2000, 3000, 5000)
    assert DEFAULT_RADIUS == 2000
    assert estimated_bytes(2000) == 251 * 251 * 12 * 1024


def test_available() -> None:
    assert not pregen_available(ServerSoftware.VANILLA)
    for software in (
        ServerSoftware.PAPER,
        ServerSoftware.FABRIC,
        ServerSoftware.NEOFORGE,
        ServerSoftware.FORGE,
    ):
        assert pregen_available(software)
    assert CHUNKY.project_id == "fALzjamp"


# --------------------------------------------------------------------------- installing Chunky


def _install(fake: Modrinth, tmp_path: Path, software: ServerSoftware) -> tuple[Path, Any]:
    transport = httpx2.MockTransport(fake)
    catalog = PluginCatalog(
        RemoteJson(build_http_client(transport=transport), JsonCache(tmp_path / "cache")),
        ADDON_CATALOGS[software],
    )
    server_dir = tmp_path / "server"
    server_dir.mkdir()
    result = install_addons(
        catalog,
        build_http_client(transport=transport),
        server_dir,
        software,
        "1.21.4",
        (CHUNKY,),
    )
    return server_dir, result


def test_install_chunky_on_paper(tmp_path: Path) -> None:
    fake = Modrinth()
    fake.publish(CHUNKY.project_id, "Chunky", _mod_bytes(None))  # a plugin.yml

    server_dir, result = _install(fake, tmp_path, ServerSoftware.PAPER)

    assert [item.name for item in result.installed] == ["Chunky"]
    (jar,) = (server_dir / "plugins").iterdir()
    assert read_plugin(jar).problem is None
    assert not (server_dir / "mods").exists()


def test_install_chunky_on_fabric_brings_fabric_api(tmp_path: Path) -> None:
    fake = Modrinth()
    fake.publish(
        CHUNKY.project_id,
        "Chunky",
        _mod_bytes('{"schemaVersion": 1, "id": "chunky", "version": "1.4.27"}'),
        requires=(FABRIC_API_ID,),
    )
    fake.publish(FABRIC_API_ID, "Fabric API", _zip(FABRIC_API))

    server_dir, result = _install(fake, tmp_path, ServerSoftware.FABRIC)

    assert [item.name for item in result.installed] == ["Chunky", "Fabric API"]
    assert len(list((server_dir / "mods").iterdir())) == 2


# --------------------------------------------------------------------------- the table


def test_world_pregen_row_goes_with_server(session: Session) -> None:
    server = Server(
        name="Survie",
        software=ServerSoftware.FABRIC,
        minecraft_version="26.3",
        java_major=25,
        memory_min_mb=1024,
        memory_max_mb=2048,
        port=25565,
        max_players=10,
        gamemode="survival",
        difficulty="normal",
    )
    session.add(server)
    session.flush()
    session.add(WorldPregen(server_id=server.id, radius_blocks=2000))
    session.commit()

    row = session.get(WorldPregen, server.id)
    assert row is not None
    assert (row.chunks, row.percent, row.state, row.started) == (0, 0.0, PregenState.WAITING, False)

    session.delete(server)
    session.commit()
    assert session.scalars(select(WorldPregen)).all() == []
