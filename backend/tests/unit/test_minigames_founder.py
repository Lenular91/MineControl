"""The founder's menu in the minigames' data pack (ADR 0073)."""

import re
from typing import Any

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack, _settings

BUNDLE = minigames_bundle()
GAMES = [game.id for game in BUNDLE.games]
ARENAS = [*GAMES, *(room for room, _ in BUNDLE.rooms)]
ITEM = 'custom_data~{mj:"fondateur"}'
ONLY = "execute unless score @s mj_titre matches 1 run return run function minijeux:fondateur/refus"


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _founder(name: str) -> str:
    return _function(f"fondateur/{name}")


def _window(name: str) -> dict[str, Any]:
    window: dict[str, Any] = _settings(f"zMenu/inventories/mj_{name}.yml")
    return window


def _actions(button: dict[str, Any]) -> list[dict[str, Any]]:
    found = list(button.get("actions", ()))
    for wanted in button.get("click-requirement", {}).values():
        found += wanted["success"]
    return found


def _orders(name: str) -> dict[str, list[int]]:
    """What each button of a window asks for."""
    return {
        key: [
            int(command.removeprefix("trigger mj_fond set "))
            for action in _actions(button)
            for command in action.get("commands", ())
            if command.startswith("trigger mj_fond set ")
        ]
        for key, button in _window(name)["items"].items()
    }


def _answers() -> dict[int, str]:
    """The function each order runs."""
    asked = _founder("demande")
    return {
        int(value): run
        for value, run in re.findall(
            r"if score #q mj_n matches (\d+) run return run (.+)$", asked, re.M
        )
    }


def test_every_order_first_checks_the_title() -> None:
    """The trigger, the command and the announcement all come from the players."""
    for name in ("demande", "ouvre", "dit"):
        assert ONLY in _founder(name).splitlines()[:5], name
    enabled = [
        line
        for text in _data_pack().values()
        for line in text.splitlines()
        if "enable" in line and "mj_fond" in line
    ]
    assert enabled
    assert all(
        "@s mj_fond" in line or "@a[scores={mj_titre=1}] mj_fond" in line for line in enabled
    )


def test_the_item_goes_to_the_founder_alone() -> None:
    each = _founder("seconde")
    gives = [line for line in each.splitlines() if "item replace" in line]
    assert gives
    assert all("mj_titre=1" in line and "gamemode=adventure" in line for line in gives)
    taken = next(line for line in each.splitlines() if "clear @s" in line)
    assert "unless score @s mj_titre matches 1" in taken
    assert ITEM in taken


@pytest.mark.parametrize("arena", ARENAS)
def test_the_item_goes_away_when_the_game_starts(arena: str) -> None:
    assert f"clear @a[tag=mj_{arena}] *[{ITEM}]" in _function(f"phase/{arena}_2")


def test_the_menu_holds_the_six_things_asked_for() -> None:
    buttons = _orders("fondateur")
    assert set(buttons) == {"envoyer", "rappeler", "lancer", "arreter", "annonce", "joueurs"}
    answers = _answers()
    for name, orders in buttons.items():
        assert len(orders) == 1, name
        assert orders[0] in answers, name


def test_a_launch_asks_for_the_right_of_the_plugin() -> None:
    """The order belongs to the arenas' plugin: without the right, the menu says what is missing."""
    launch = _window("fondateur")["items"]["lancer"]["click-requirement"]["droit"]
    assert launch["requirements"][0]["type"] == "permission"
    assert launch["requirements"][0]["permission"].startswith("battlearena.command.")
    assert launch["deny"]


@pytest.mark.parametrize("game", GAMES)
def test_everybody_can_be_sent_to_each_game(game: str) -> None:
    (order,) = _orders("fondateur_envoi")[game]
    assert _answers()[order] == f"function minijeux:fondateur/envoie_{game}"
    lines = _founder(f"envoie_{game}").splitlines()
    assert lines[-1] == f"function minijeux:soiree/aller_{game}"
    assert "fondateur/occupe" in lines[0]  # never over a game that is on
    assert "return run" in lines[0]


def test_a_game_under_way_is_seen_in_every_arena() -> None:
    busy = _founder("occupe")
    for arena in ARENAS:
        assert (
            f"if score #{arena} mj_n matches 1.. if score #{arena}_p mj_n matches 2..3 run return 1"
            in busy
        )


def test_calling_back_asks_first_when_a_game_is_on() -> None:
    lines = _founder("rappelle").splitlines()
    assert "fondateur/occupe" in lines[0]
    assert "mj_fondateur_rappel" in lines[0]
    assert lines[-1] == "function minijeux:soiree/rappel"
    (sure,) = _orders("fondateur_rappel")["oui"]
    assert _answers()[sure] == "function minijeux:soiree/rappel"


@pytest.mark.parametrize("arena", ARENAS)
def test_a_game_only_starts_early_during_its_countdown(arena: str) -> None:
    number = ARENAS.index(arena) + 1
    window = _window(f"lancer_{arena}")
    command = window["open-requirement"]["deny"][0]["commands"][0]
    assert command == _window(f"entrer_{arena}")["open-requirement"]["deny"][0]["commands"][
        0
    ].replace(" join", " advance")
    starts = [line for line in _founder("part").splitlines() if f'"mj_lancer_{arena}"' in line]
    assert len(starts) == 1
    assert f"if score #a mj_n matches {number} if score #{arena}_p mj_n matches 1 run" in starts[0]


@pytest.mark.parametrize("arena", ARENAS)
def test_stopping_one_game_leaves_the_others_alone(arena: str) -> None:
    stop = _founder(f"arrete_{arena}")
    assert f"scoreboard players set #{arena}_x mj_n 1" in stop  # nobody scores
    assert re.findall(r"set #(\w+)_x mj_n", stop) == [arena]
    assert set(re.findall(r"@a\[tag=mj_(\w+?)\]", stop)) == {arena}
    assert "mj_quitter" in stop
    if f"function/{arena}/sortie.mcfunction" in _data_pack():
        assert f"schedule clear minijeux:{arena}/sortie" in stop


def test_the_list_of_the_games_shows_those_with_players() -> None:
    listed = _founder("arenes")
    for number, arena in enumerate(ARENAS, 1):
        assert f"execute if score #{arena} mj_n matches 1.." in listed
        assert f"n:{number}," in listed
    places = [key for key in _window("fondateur_arenes")["items"] if key.startswith("partie_")]
    answers = _answers()
    for key in places:
        (order,) = _orders("fondateur_arenes")[key]
        assert order in answers
    (sure,) = _orders("fondateur_arret")["oui"]
    assert _answers()[sure] == "function minijeux:fondateur/arrete"


def test_the_announcement_is_never_run_as_a_command() -> None:
    """Whatever is typed stays in a storage."""
    command = _settings("zMenu/commands/fondateur.yml")["commands"]["annonce"]
    lines = command["actions"][0]["commands"]
    typed = [line for line in lines if "%message%" in line]
    assert typed == ['data modify storage minijeux:fondateur dit set value "%message%"']
    said = _founder("dit")
    assert '"storage":"minijeux:fondateur"' in said.replace(" ", "")
    assert not any(line.startswith("$") for line in said.splitlines())
    assert "title @a title" in said
    assert "tellraw @a" in said
    assert said.splitlines()[-1] == "data remove storage minijeux:fondateur dit"


def test_the_players_are_shown_by_their_heads() -> None:
    items = _window("fondateur_joueurs")["items"]
    heads = {key: item for key, item in items.items() if key.startswith("joueur_")}
    assert len(heads) == 20  # the most the server takes
    answers = _answers()
    for key, orders in _orders("fondateur_joueurs").items():
        if key in heads:
            (order,) = orders  # one click, whichever: nobody is thrown out by a right click
            assert "fondateur/vise" in answers[order] and 'fait:"montre"' in answers[order]
    card = _orders("fondateur_joueur")
    assert 'fait:"va"' in answers[card["aller"][0]]
    assert 'fait:"expulse"' in answers[card["expulser"][0]]
    assert "tag=!mj_fd_moi" in _founder("joueurs")  # never themselves


def test_nobody_is_thrown_out_with_one_click() -> None:
    kicks = {
        name: [
            command
            for button in _window(name)["items"].values()
            for action in _actions(button)
            if action["type"] == "console_command"
            for command in action["commands"]
            if command.startswith("kick ")
        ]
        for name in ("fondateur", "fondateur_joueurs", "fondateur_joueur", "fondateur_expulse")
    }
    assert not kicks["fondateur_joueur"]
    assert not kicks["fondateur"]
    assert not kicks["fondateur_joueurs"]
    assert len(kicks["fondateur_expulse"]) == 1
    assert kicks["fondateur_expulse"][0].startswith("kick %zmenu_argument_j% ")


@pytest.mark.parametrize(
    ("name", "asks", "who", "back"),
    [
        ("rappel", "Rappeler", None, "ouvre"),
        ("arret", "Arrêter", "%zmenu_argument_t%", "arenes"),
        ("expulse", "Expulser", "%zmenu_argument_j%", "joueurs"),
    ],
)
def test_a_confirmation_says_what_happens_and_to_whom(
    name: str, asks: str, who: str | None, back: str
) -> None:
    window = _window(f"fondateur_{name}")
    text = str(window)
    for vague in ("Tu es sûr", "Vraiment", "Réfléchis"):
        assert vague not in text
    assert asks in window["name"]  # for who has no pack too
    assert who is None or who in window["name"]
    # changing one's mind leads to the page before, not out of the menu
    (no,) = _orders(f"fondateur_{name}")["non"]
    assert _answers()[no].endswith(f"fondateur/{back}")


def test_a_founder_who_plays_cannot_jump_to_a_player() -> None:
    go = _founder("va").splitlines()
    refused = next(k for k, line in enumerate(go) if "fondateur/joue" in line)
    moved = next(k for k, line in enumerate(go) if "mj_fd_t" in line or line.startswith("tp "))
    assert refused < moved
    tp = [line for line in _founder("rejoint").splitlines() if " tp @s " in line]
    assert tp
    assert all("gamemode=spectator" in line for line in tp)


@pytest.mark.parametrize("arena", ARENAS)
def test_the_founder_can_watch_every_arena(arena: str) -> None:
    command = _window(f"voir_{arena}")["open-requirement"]["deny"][0]["commands"][0]
    assert command.endswith(" spectate")


def test_the_commands_of_the_founder() -> None:
    commands = _settings("zMenu/commands/fondateur.yml")["commands"]
    assert set(commands) == {"fondateur", "annonce"}
    assert commands["fondateur"]["actions"][0]["commands"] == [
        "execute as %player% at @s run function minijeux:fondateur/ouvre"
    ]
