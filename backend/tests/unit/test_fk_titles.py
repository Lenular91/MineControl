"""The title of a Fallen Kingdom's game master (ADR 0072)."""

import gzip
import json
from pathlib import Path

import pytest
from test_fallen_kingdom import READY, TEAMS, Game, game  # noqa: F401 - a fixture

from minecontrol.db.models import Server
from minecontrol.services import fk_titles, nbt

SAVED = "FkPI:\n  Nametag:\n    use-main-scoreboard: {}\n"
EMPTY: dict[str, object] = {"data": {"PlayerScores": [], "Objectives": [], "Teams": []}}


def _join(name: str) -> str:
    return f"minecraft:team join mc_maitre @a[name={name},team=]"


def _login(game: Game, server_id: str, name: str) -> None:  # noqa: F811
    game.tracker.line(
        server_id,
        f"[12:00:00 INFO]: {name}[/127.0.0.1:50441] logged in with entity id 78 at ([w]1, 2, 3)",
    )


def test_the_master_gets_a_title_when_the_server_is_ready(game: Game) -> None:  # noqa: F811
    server_id = game.server()
    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.run(server_id)
    game.tracker.line(server_id, READY)
    assert game.titles[0] == "minecraft:team add mc_maitre"
    prefix = next(c for c in game.titles if " prefix " in c)
    assert prefix.isascii(), "any console can read it"
    assert json.loads(prefix.split(" prefix ")[1])["text"] == "♛ MAÎTRE DU JEU "
    assert game.titles[-2:] == ["minecraft:team empty mc_maitre", _join("Maitre")]


def test_the_title_comes_back_with_the_master_only(game: Game) -> None:  # noqa: F811
    server_id = game.server()
    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.run(server_id)
    _login(game, server_id, "Alice")
    assert game.titles == []
    _login(game, server_id, "maitre")
    assert game.titles == [_join("maitre")], "the name as the game writes it"


def test_another_master_takes_the_title_at_once(game: Game) -> None:  # noqa: F811
    server_id = game.server()
    game.service.set_teams(server_id, "Maitre", TEAMS)
    assert game.titles == [], "the server is stopped"
    game.run(server_id)
    game.service.set_teams(server_id, "Maitre", TEAMS)
    assert game.titles == [], "the same one"
    game.service.set_teams(server_id, "Autre", TEAMS)
    assert game.titles[-2:] == ["minecraft:team empty mc_maitre", _join("Autre")]
    game.service.set_teams(server_id, None, TEAMS)
    assert game.titles[-1] == "minecraft:team empty mc_maitre"


def test_a_master_taken_out_of_a_team_gets_the_title_back(game: Game) -> None:  # noqa: F811
    server_id = game.server()
    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.run(server_id)
    game.service.prepare(server_id)
    assert game.titles[-1] == _join("Maitre")


def _old(game: Game, saved: str | None = "true") -> tuple[str, Path]:  # noqa: F811
    server_id = game.server()
    with game.database.session() as session:
        server = session.get(Server, server_id)
        assert server is not None
        server.minecraft_version = "1.8.8"
        session.commit()
    folder = game.servers_dir / server_id
    (folder / "server.properties").write_text("level-name=chateaux\n", encoding="utf-8")
    if saved is not None:
        save = folder / "plugins/FallenKingdom/save.yml"
        save.parent.mkdir(parents=True)
        save.write_text(SAVED.format(saved), encoding="utf-8")
    board = folder / "chateaux/data/scoreboard.dat"
    board.parent.mkdir(parents=True)
    board.write_bytes(gzip.compress(nbt.root(EMPTY)))
    return server_id, board


def _teams(board: Path) -> list[dict[str, object]]:
    teams: list[dict[str, object]] = nbt.read(gzip.decompress(board.read_bytes()))["data"]["Teams"]
    return teams


def test_before_1_13_the_title_is_written_in_the_world(game: Game) -> None:  # noqa: F811
    """No command of these versions writes a prefix, and « color » would erase it."""
    server_id, board = _old(game)
    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.service.before_start(server_id)
    game.service.before_start(server_id)
    [team] = _teams(board)
    assert team["Name"] == "mc_maitre"
    assert team["Prefix"] == "§6§l♛ MAÎTRE §d"
    assert len(str(team["Prefix"])) <= 16, "more would disconnect the players"

    game.run(server_id)
    game.tracker.line(server_id, READY)
    assert game.titles == [
        "minecraft:scoreboard teams empty mc_maitre",
        "minecraft:scoreboard teams join mc_maitre @a[name=Maitre,team=]",
    ]


@pytest.mark.parametrize("saved", ["false", None])
def test_the_world_is_left_alone_when_the_plugin_would_change_its_teams(
    game: Game,  # noqa: F811
    saved: str | None,
) -> None:
    """At its first start, it only uses the game's teams if there is none yet."""
    server_id, board = _old(game, saved)
    before = board.read_bytes()
    game.service.before_start(server_id)
    assert board.read_bytes() == before


def test_an_unreadable_file_does_not_stop_the_start(game: Game) -> None:  # noqa: F811
    server_id, board = _old(game)
    board.write_bytes(b"not a file of the game")
    game.service.before_start(server_id)
    assert board.read_bytes() == b"not a file of the game"
    game.service.before_start("f" * 32)


def test_a_recent_world_is_never_written(game: Game) -> None:  # noqa: F811
    server_id = game.server()
    game.service.before_start(server_id)
    assert list((game.servers_dir / server_id).iterdir()) == []


def test_other_teams_and_scores_stay_as_they_were() -> None:
    fields = {
        "data": {
            "PlayerScores": [{"Name": "Ana", "Score": 3, "Locked": nbt.Byte(1)}],
            "Objectives": [],
            "Teams": [{"Name": "Rouge", "Players": ["Ana", "Bob"], "Seen": nbt.Long(5)}],
            "Mixed": {"a": nbt.Short(2), "b": 1.5, "c": nbt.Float(0.5), "d": b"xy"},
            "Arrays": {"i": nbt.Ints(b"\0\0\0\1"), "l": nbt.Longs(b"\0" * 8)},
        }
    }
    data = nbt.root(fields)  # type: ignore[arg-type]
    assert nbt.root(nbt.read(data)) == data
    written = nbt.read(fk_titles.with_team(data))
    assert written["data"]["PlayerScores"] == fields["data"]["PlayerScores"]
    assert [team["Name"] for team in written["data"]["Teams"]] == ["Rouge", "mc_maitre"]
    for broken in (b"", b"\x0a", data[:-9], b"\x09" + data[1:]):
        with pytest.raises(ValueError, match="NBT"):
            nbt.read(broken)
