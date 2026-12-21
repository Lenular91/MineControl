"""Lock chests read from the FallenKingdom save, without a running game."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_fallen_kingdom import Game
from test_fallen_kingdom import game as game  # fixture

from minecontrol.services.fk_chests import LockedChest, load_chests, read_chests

SAVE = """
FkPI:
  LockedChestsManager:
    LockedChests:
      0-134-45:
        Loc: {World: FK_a, x: 0, y: 134, z: 45}
        State: LOCKED
        Time: 30
        Day: 2
        Name: CoffreJour2
      9-70-9:
        Loc: {World: autre, x: 9, y: 70, z: 9}
        State: LOCKED
        Time: 5
        Day: 1
        Name: Ailleurs
Game: {State: BEFORE_STARTING}
"""

FIRST = LockedChest("0-134-45", 0, 134, 45, 2, 30, "CoffreJour2", "LOCKED")


def test_chests_of_the_active_world_only() -> None:
    assert read_chests(SAVE, "FK_a") == [FIRST]


def test_world_name_is_case_insensitive() -> None:
    assert read_chests(SAVE, "fk_A") == [FIRST]


@pytest.mark.parametrize(
    ("line", "bad"),
    [
        ("Day: 2", "Day: -1"),
        ("Day: 2", "Day: x"),
        ("Time: 30", "Time: 99999"),
        ("Name: CoffreJour2", "Name: ''"),
        ("Name: CoffreJour2", "Name: 'a§cb'"),
        ("x: 0, y: 134", "x: 0, y: 99999"),
    ],
)
def test_invalid_entries_are_skipped(line: str, bad: str) -> None:
    assert read_chests(SAVE.replace(line, bad, 1), "FK_a") == []


@pytest.mark.parametrize("text", ["", "{", "FkPI: 3", "FkPI: {LockedChestsManager: []}"])
def test_unexpected_save_gives_no_chests(text: str) -> None:
    assert read_chests(text, "FK_a") == []


def test_an_unknown_state_reads_as_locked() -> None:
    assert read_chests(SAVE.replace("State: LOCKED", "State: ODD", 1), "FK_a")[0].state == "LOCKED"


def test_missing_save_gives_no_chests(tmp_path: Path) -> None:
    assert load_chests(tmp_path) == []


def test_chests_route_reads_the_active_world(client: TestClient, game: Game) -> None:
    sid = game.server()
    directory = game.servers_dir / sid
    (directory / "server.properties").write_text("level-name=FK_a\n", encoding="utf-8")
    save = directory / "plugins" / "FallenKingdom" / "save.yml"
    save.parent.mkdir(parents=True)
    save.write_text(SAVE, encoding="utf-8")
    response = client.get(f"/api/v1/servers/{sid}/fk/chests")
    assert response.status_code == 200, response.text
    assert response.json() == [
        {
            "key": "0-134-45",
            "x": 0,
            "y": 134,
            "z": 45,
            "day": 2,
            "seconds": 30,
            "name": "CoffreJour2",
            "state": "LOCKED",
        }
    ]
