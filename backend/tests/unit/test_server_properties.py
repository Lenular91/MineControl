from pathlib import Path

import pytest

from minecontrol.db.models import Difficulty, GameMode, Server, ServerSoftware
from minecontrol.services.server_properties import (
    EULA_FILE,
    PROPERTIES_FILE,
    escape_value,
    managed_properties,
    update_properties,
    write_eula,
)


@pytest.mark.parametrize(
    ("value", "escaped"),
    [
        ("A Minecraft Server", "A Minecraft Server"),
        ("Café §aVert", "Caf\\u00E9 \\u00A7aVert"),
        ("🎮", "\\uD83C\\uDFAE"),  # surrogate pair, as Java expects
        ("a=b:c#d!e", "a\\=b\\:c\\#d\\!e"),
        (" lead", "\\ lead"),
        ("back\\slash", "back\\\\slash"),
        ("two\nlines\ttab", "two\\nlines\\ttab"),
        ("", ""),
    ],
)
def test_escape_value(value: str, escaped: str) -> None:
    assert escape_value(value) == escaped
    assert escape_value(value).isascii()


def test_managed_properties_use_numbers_for_every_version() -> None:
    server = Server(
        name="x",
        software=ServerSoftware.VANILLA,
        minecraft_version="1.12.2",
        java_major=8,
        memory_min_mb=1024,
        memory_max_mb=2048,
        port=25570,
        max_players=7,
        gamemode=GameMode.CREATIVE,
        difficulty=Difficulty.HARD,
        motd="Salut",
    )

    assert managed_properties(server) == {
        "server-port": "25570",
        "max-players": "7",
        "gamemode": "1",
        "difficulty": "3",
        "motd": "Salut",
    }


def _read(directory: Path) -> str:
    return (directory / PROPERTIES_FILE).read_text(encoding="ascii")


def test_creates_the_file(tmp_path: Path) -> None:
    update_properties(tmp_path, {"server-port": "25565", "motd": "Été"})

    lines = _read(tmp_path).splitlines()
    assert lines[0].startswith("#")
    assert lines[1:] == ["server-port=25565", "motd=\\u00C9t\\u00E9"]


def test_keeps_other_lines_and_replaces_managed_keys(tmp_path: Path) -> None:
    (tmp_path / PROPERTIES_FILE).write_text(
        "#Minecraft server properties\n"
        "level-seed=42\n"
        "server-port=25565\n"
        "motd=Old\n"
        "server-port=1\n"  # duplicate: dropped
        "white-list=true\n",
        encoding="ascii",
    )

    update_properties(tmp_path, {"server-port": "25570", "motd": "New", "max-players": "5"})

    assert _read(tmp_path).splitlines() == [
        "#Minecraft server properties",
        "level-seed=42",
        "server-port=25570",
        "motd=New",
        "white-list=true",
        "max-players=5",
    ]
    assert not list(tmp_path.glob(".*.tmp"))


@pytest.mark.parametrize("encoding", ["utf-8", "latin-1"])
def test_files_written_by_minecraft_stay_readable(tmp_path: Path, encoding: str) -> None:
    # Recent versions write UTF-8, older ones ISO-8859-1.
    (tmp_path / PROPERTIES_FILE).write_text("level-name=Monde é\nmotd=x\n", encoding=encoding)

    update_properties(tmp_path, {"motd": "y"})

    assert _read(tmp_path).splitlines() == ["level-name=Monde \\u00E9", "motd=y"]


def test_eula_file(tmp_path: Path) -> None:
    write_eula(tmp_path)

    lines = (tmp_path / EULA_FILE).read_text(encoding="ascii").splitlines()
    assert lines[-1] == "eula=true"
    assert "https://aka.ms/MinecraftEULA" in lines[0]


def test_read_properties_round_trip(tmp_path: Path) -> None:
    from minecontrol.services.server_properties import read_properties

    (tmp_path / PROPERTIES_FILE).write_text(
        "#comment\nlevel-name = Monde\nmotd:Caf\\u00E9 \\= ok\nempty=\n", encoding="ascii"
    )
    update_properties(tmp_path, {"server-port": "25570"})

    assert read_properties(tmp_path / PROPERTIES_FILE) == {
        "level-name": "Monde",
        "motd": "Café = ok",
        "empty": "",
        "server-port": "25570",
    }
    assert read_properties(tmp_path / "missing.properties") == {}
