"""Lock chests read from the FallenKingdom save, without a running game."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_fallen_kingdom import Game
from test_fallen_kingdom import game as game  # fixture

from minecontrol.db.models import Server
from minecontrol.services import fk_commands
from minecontrol.services.errors import ConflictError, NotFoundError
from minecontrol.services.fk_chests import (
    ChestContent,
    ChestSlot,
    InvalidChestDataError,
    LockedChest,
    answer,
    load_chests,
    parse_items,
    read_chests,
    write_commands,
)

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


@pytest.mark.parametrize("state", ["State: ODD", ""])
def test_an_unknown_state_stays_unknown(state: str) -> None:
    assert read_chests(SAVE.replace("State: LOCKED", state, 1), "FK_a")[0].state == "UNKNOWN"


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


# --------------------------------------------------------------- console data

P = "[13:00:00 INFO]: "
LOG = "0, 134, 45 has the following block data: "


def test_parse_items_modern_and_legacy() -> None:
    slots = parse_items(
        '[{Slot: 13b, count: 32, id: "minecraft:dark_oak_log"}, '
        '{Count: 3b, Slot: 0b, id: "minecraft:golden_apple"}]'
    )
    assert slots[13] == ChestSlot(item="dark_oak_log", amount=32, protected=False)
    assert slots[0] == ChestSlot(item="golden_apple", amount=3, protected=False)
    assert len(slots) == 27 and slots.count(None) == 25


def test_custom_items_are_protected() -> None:
    slots = parse_items(
        '[{Slot: 1b, count: 1, id: "minecraft:diamond_sword", components: '
        '{"minecraft:enchantments": {levels: {"minecraft:sharpness": 5}}}}, '
        "{Slot: 2b, Count: 1b, id: 'minecraft:book', tag: {pages: [I;1,2]}}]"
    )
    assert slots[1] == ChestSlot(item="diamond_sword", amount=1, protected=True)
    assert slots[2] is not None and slots[2].protected


@pytest.mark.parametrize(
    "bad",
    [
        '[{Slot: 27b, count: 1, id: "minecraft:stone"}]',
        "[{Slot: 1b}]",
        '[{Slot: 1b, count: 1, id: "minecraft:stone"}, {Slot: 1b, count: 2, id: "minecraft:tnt"}]',
        '[{Slot: 1b, count: 0, id: "minecraft:stone"}]',
        '[{Slot: 1b, count: 1, id: "minecraft:Bad Id"}]',
        "{",
        "[" * 64,
        "x" * 70000,
    ],
)
def test_bad_data_is_refused(bad: str) -> None:
    with pytest.raises(InvalidChestDataError):
        parse_items(bad)


def test_answer_lines() -> None:
    assert answer(P + LOG + "[]", 0, 134, 45) == "[]"
    assert answer("[13:00:00] [Server thread/INFO]: " + LOG + "[]", 0, 134, 45) == "[]"
    assert answer(P + "Found no elements matching Items", 0, 134, 45) == ""
    assert answer(P + "That position is not loaded", 0, 134, 45) == "unloaded"
    assert answer(P + "The target block is not a block entity", 0, 134, 45) == "not_container"
    assert answer(P + "<Bob> " + LOG + "[]", 0, 134, 45) is None
    assert answer(P + "1, 134, 45 has the following block data: []", 0, 134, 45) is None
    assert answer(LOG + "[]", 0, 134, 45) is None


def test_write_commands_only_changed_unprotected_slots() -> None:
    before: list[ChestSlot | None] = [None] * 27
    before[0] = ChestSlot(item="stone", amount=1, protected=True)
    before[5] = ChestSlot(item="dirt", amount=2, protected=False)
    after = list(before)
    after[0] = None
    after[3] = ChestSlot(item="tnt", amount=4, protected=False)
    after[5] = None
    assert write_commands(0, 134, 45, before, after) == [
        "item replace block 0 134 45 container.3 with minecraft:tnt 4",
        "item replace block 0 134 45 container.5 with minecraft:air",
    ]


# --------------------------------------------------------------- service


def _chest_server(game: Game) -> str:
    sid = game.server()
    directory = game.servers_dir / sid
    (directory / "server.properties").write_text("level-name=FK_a\n", encoding="utf-8")
    save = directory / "plugins" / "FallenKingdom" / "save.yml"
    save.parent.mkdir(parents=True)
    save.write_text(SAVE, encoding="utf-8")
    game.service.set_teams(sid, "Maitre", [])
    game.run(sid)
    return sid


class Chest:
    """A chest the fake console reads and writes like the game."""

    def __init__(self, game: Game) -> None:
        self.items = '[{Slot: 13b, count: 32, id: "minecraft:dark_oak_log"}]'
        self.replies = 0
        self.accept = True
        game.reply = self

    def __call__(self, command: str) -> str | None:
        if (
            self.accept
            and command == "item replace block 0 134 45 container.1 with minecraft:golden_apple 3"
        ):
            self.items = self.items[:-1] + ', {Slot: 1b, count: 3, id: "minecraft:golden_apple"}]'
        if command == "data get block 0 134 45 Items":
            self.replies += 1
            return P + LOG + self.items
        return None


def test_open_and_save_a_chest(game: Game) -> None:
    sid = _chest_server(game)
    chest = Chest(game)
    opened = game.service.open_chest(sid, "0-134-45")
    assert opened.slots[13] == ChestSlot(item="dark_oak_log", amount=32, protected=False)
    slots = list(opened.slots)
    slots[1] = ChestSlot(item="golden_apple", amount=3, protected=False)
    game.sent.clear()
    saved = game.service.save_chest(sid, "0-134-45", ChestContent(token=opened.token, slots=slots))
    assert "item replace block 0 134 45 container.1 with minecraft:golden_apple 3" in game.sent
    assert chest.replies == 3  # open, check before writing, final read
    assert saved.token != opened.token
    assert saved.slots == slots


@pytest.mark.parametrize("partial", [False, True])
def test_ignored_or_partial_writes_require_a_new_read(game: Game, partial: bool) -> None:
    sid = _chest_server(game)
    chest = Chest(game)
    chest.accept = partial
    opened = game.service.open_chest(sid, "0-134-45")
    opened.slots[1] = ChestSlot(item="golden_apple", amount=3)
    opened.slots[2] = ChestSlot(item="diamond", amount=2)
    with pytest.raises(ConflictError) as error:
        game.service.save_chest(sid, "0-134-45", opened)
    assert error.value.code == "fk_chest_unconfirmed"
    game.sent.clear()
    with pytest.raises(ConflictError):
        game.service.save_chest(sid, "0-134-45", opened)
    assert not game.sent
    current = game.service.open_chest(sid, "0-134-45")
    assert current.slots[1] == (opened.slots[1] if partial else None)
    assert current.slots[2] is None


def test_restarted_server_rejects_an_old_edit(game: Game) -> None:
    sid = _chest_server(game)
    Chest(game)
    opened = game.service.open_chest(sid, "0-134-45")
    game.run(sid)
    opened.slots[13] = None
    game.sent.clear()
    with pytest.raises(ConflictError):
        game.service.save_chest(sid, "0-134-45", opened)
    assert not game.sent


def test_negative_coordinates_target_the_middle_of_the_block() -> None:
    assert fk_commands.teleport("Maitre", -10, 64, -1) == "minecraft:tp Maitre -9.5 65 -0.5"


def test_a_chest_changed_in_game_is_not_overwritten(game: Game) -> None:
    sid = _chest_server(game)
    chest = Chest(game)
    opened = game.service.open_chest(sid, "0-134-45")
    chest.items = "[]"
    game.sent.clear()
    with pytest.raises(ConflictError, match="changed"):
        game.service.save_chest(sid, "0-134-45", opened)
    assert not [c for c in game.sent if c.startswith("item replace")]


def test_unloaded_and_silent_chests(game: Game) -> None:
    sid = _chest_server(game)
    game.reply = lambda c: P + "That position is not loaded" if c.startswith("data get") else None
    with pytest.raises(ConflictError) as unloaded:
        game.service.open_chest(sid, "0-134-45")
    assert unloaded.value.code == "fk_chest_unloaded"
    game.reply = None
    game.service.chest_timeout = 0.1
    with pytest.raises(ConflictError) as silent:
        game.service.open_chest(sid, "0-134-45")
    assert silent.value.code == "fk_chest_timeout"


def test_an_empty_chest_opens(game: Game) -> None:
    sid = _chest_server(game)
    game.reply = lambda c: P + "Found no elements matching Items" if c.startswith("data") else None
    assert game.service.open_chest(sid, "0-134-45").slots == [None] * 27


def test_old_versions_and_unknown_chests(game: Game) -> None:
    sid = _chest_server(game)
    Chest(game)
    with pytest.raises(NotFoundError):
        game.service.open_chest(sid, "1-2-3")
    with game.database.session() as session:
        server = session.get(Server, sid)
        assert server is not None
        server.minecraft_version = "1.16.5"
        session.commit()
    with pytest.raises(ConflictError) as old:
        game.service.open_chest(sid, "0-134-45")
    assert old.value.code == "fk_chest_version"


def test_teleport_to_a_chest(game: Game) -> None:
    sid = _chest_server(game)
    game.online = []
    with pytest.raises(ConflictError) as offline:
        game.service.chest_tp(sid, "0-134-45")
    assert offline.value.code == "game_master_offline"
    game.online = ["Maitre"]
    game.service.chest_tp(sid, "0-134-45")
    assert game.sent[-1] == "minecraft:tp Maitre 0.5 135 45.5"


def test_chest_routes(client: TestClient, game: Game) -> None:
    sid = _chest_server(game)
    Chest(game)
    game.online = ["Maitre"]
    url = f"/api/v1/servers/{sid}/fk/chests/0-134-45"
    opened = client.post(url + "/open")
    assert opened.status_code == 200, opened.text
    assert opened.json()["slots"][13] == {"item": "dark_oak_log", "amount": 32, "protected": False}
    assert client.put(url, json=opened.json()).status_code == 200
    assert client.post(url + "/tp").status_code == 204
    assert client.post(f"/api/v1/servers/{sid}/fk/chests/../open").status_code in (404, 422)


REMOVED = "[21:27:05] [Server thread/INFO]: [Fk] Le coffre à crocheter CoffreJour2 a été supprimé."


@pytest.mark.parametrize(
    "line",
    [
        REMOVED,
        "\x1b[0;31m[21:27:05 INFO]: [Fk] \x1b[0;35m"
        "Le coffre à crocheter CoffreJour2 a été supprimé.",
        "[21:27:05 INFO]: [Fk] The hookable chest CoffreJour2 has been removed.",
    ],
)
def test_a_removed_chest_disappears_before_the_plugin_saves(game: Game, line: str) -> None:
    sid = _chest_server(game)
    Chest(game)
    game.service.tracker.line(sid, line)
    assert game.service.chests(sid) == []
    with pytest.raises(NotFoundError):
        game.service.open_chest(sid, "0-134-45")


def test_a_chat_message_does_not_hide_a_chest(game: Game) -> None:
    sid = _chest_server(game)
    game.service.tracker.line(sid, REMOVED.replace(": [Fk]", ": <Bob> [Fk]"))
    assert game.service.chests(sid) == [FIRST]


def test_the_rewritten_save_is_trusted_again(game: Game) -> None:
    sid = _chest_server(game)
    game.service.tracker.line(sid, REMOVED)
    save = game.servers_dir / sid / "plugins" / "FallenKingdom" / "save.yml"
    later = save.stat().st_mtime + 5
    save.write_text(SAVE, encoding="utf-8")  # the same name placed again, then saved
    os.utime(save, (later, later))
    assert game.service.chests(sid) == [FIRST]


def test_a_new_run_forgets_removals(game: Game) -> None:
    sid = _chest_server(game)
    game.service.tracker.line(sid, REMOVED)
    game.service.tracker.begin(sid)
    assert game.service.chests(sid) == [FIRST]
