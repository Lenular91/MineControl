"""The profile of a player: games, wins, records, achievements and rewards (ADR 0079)."""

import re
from typing import Any

import pytest
from test_minigames_create import _data_pack, _settings
from test_minigames_groups import _changes

from minecontrol.services.minigames import minigames_bundle

BUNDLE = minigames_bundle()
GAMES = [game.id for game in BUNDLE.games]
ROOMS = dict(BUNDLE.rooms)
ARENAS = [*GAMES, *ROOMS]
TOGETHER = ("hanako", "kamikakushi")  # everybody on the same side


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _profile(name: str) -> str:
    return _function(f"profil/{name}")


def _window(name: str) -> dict[str, Any]:
    window: dict[str, Any] = _settings(f"zMenu/inventories/mj_{name}.yml")
    return window


def _achievements() -> list[str]:
    names = re.findall(r"^profil/succes/(\w+)$", "\n".join(_names()), re.M)
    assert len(names) == 28
    return names


def _names() -> list[str]:
    return [
        path.removeprefix("function/").removesuffix(".mcfunction")
        for path in _data_pack()
        if path.startswith("function/")
    ]


def _orders(window: str) -> list[int]:
    return [
        int(command.removeprefix("trigger mj_prof set "))
        for button in _window(window)["items"].values()
        for action in button.get("actions", ())
        for command in action.get("commands", ())
        if command.startswith("trigger mj_prof set ")
    ]


@pytest.mark.parametrize("arena", ARENAS)
def test_a_game_is_counted_before_its_marks_go(arena: str) -> None:
    """Who won and how is read on the tags of the game: its « oublie » takes them off."""
    game = ROOMS.get(arena, arena)
    lines = _function(f"soiree/fin_{arena}").splitlines()
    count = next(k for k, line in enumerate(lines) if f"profil/compte_{arena}" in line)
    ranked = [k for k, line in enumerate(lines) if "mj_rang" in line]
    after = [k for k, line in enumerate(lines) if "/oublie" in line or "remove mj_vivant" in line]
    assert max(ranked) < count < min(after)
    assert f"tag=mj_vivant_{arena}" in lines[count]
    assert f"add @s mj_pa_{game} 1" in _profile(f"compte_{arena}")


@pytest.mark.parametrize("arena", ARENAS)
def test_a_win_needs_somebody_else_except_together(arena: str) -> None:
    text = _profile(f"compte_{arena}")
    assert text.startswith("execute unless score @s mj_rang matches 1.. run return")  # cut short
    wins = [line for line in text.splitlines() if "#pr_gagne mj_n 1" in line]
    assert wins
    alone = ROOMS.get(arena, arena) in TOGETHER
    assert all((f"#{arena}_prof mj_n matches 2.." in line) != alone for line in wins)


def test_every_game_has_its_square_with_its_numbers() -> None:
    items = _window("profil")["items"]
    opened = _profile("ouvre")
    for k, game in enumerate(GAMES, 1):
        lore = "\n".join(items[game]["item"]["lore"])
        for key, score in (("p", "mj_pa_"), ("v", "mj_vi_")):
            assert f"%zmenu_argument_{key}{k}%" in lore
            assert f"a.{key}{k} int 1 run scoreboard players get @s {score}{game}" in opened
        assert re.search(r"%zmenu_argument_r\d+%", lore), game


def test_no_window_gets_a_value_it_does_not_show_or_misses_one() -> None:
    for window, function in (
        ("profil", "ouvre_profil"),
        ("profil_succes", "ouvre_succes"),
        ("profil_recompenses", "ouvre_recompenses"),
    ):
        given = set(re.findall(r"(\w+):\$\(\1\)", _profile(function)))
        assert given == set(re.findall(r"%zmenu_argument_(\w+)%", str(_window(window))))


def test_an_achievement_is_given_once_by_our_functions_only() -> None:
    pack = _data_pack()
    for name in _achievements():
        text = _profile(f"succes/{name}")
        already = f"advancements={{minijeux:succes/{name}=true}}] run return 0"
        assert already in text.splitlines()[0]
        assert f"advancement grant @s only minijeux:succes/{name}" in text
        assert "minecraft:impossible" in pack[f"advancement/succes/{name}.json"]
        given = [
            path
            for path, other in pack.items()
            if f"function minijeux:profil/succes/{name}\n" in other + "\n"
        ]
        assert given, name


def test_only_what_is_unlocked_can_be_worn() -> None:
    """The orders come from the players: each checks the achievement behind it."""
    asked = _profile("demande")
    runs = dict(re.findall(r"#q mj_n matches (\d+) run return run function (\S+)", asked))
    for window in ("profil", "profil_succes", "profil_recompenses"):
        assert _orders(window)
        for order in _orders(window):
            assert str(order) in runs, order
    for order, run in runs.items():
        if int(order) > 100:
            text = _function(run.removeprefix("minijeux:"))
            assert "execute unless entity @s[advancements={minijeux:succes/" in text.splitlines()[0]


def test_a_reward_never_changes_a_game() -> None:
    """Particles and sounds: nothing that moves, hurts, hides or gives."""
    for name in _names():
        if re.match(r"profil/(trainee|effet)_", name):
            for line in _function(name).splitlines():
                run = line.rsplit(" run ", 1)[-1]
                assert run.startswith(("particle ", "playsound ")), (name, line)


def test_the_trails_stay_in_the_lobby() -> None:
    tick = _function("tick")
    trail = next(line for line in tick.splitlines() if "profil/trainee" in line)
    assert "unless score @s mj_lieu matches 1.." in trail


def test_no_victory_effect_in_the_horror_games() -> None:
    for arena in ARENAS:
        used = "profil/fete" in _function(f"phase/{arena}_3") + _profile(f"compte_{arena}")
        assert used == (arena not in TOGETHER), arena


def test_the_older_rounds_only_raise_the_numbers() -> None:
    text = _profile("importe")
    for game in GAMES:
        assert f"$scoreboard players set #pr_i mj_n $({game}_p)" in text
        assert f"$scoreboard players operation $(nom) mj_pa_{game} > #pr_i mj_n" in text
        assert f"$scoreboard players operation $(nom) mj_vi_{game} > #pr_i mj_n" in text


def test_the_profile_opens_from_an_item_and_a_command() -> None:
    items = _changes("plugins/Akropolis/config.yml")["custom_join_items"]["items"]
    assert items["profil"]["actions"] == ["[COMMAND] profil"]
    assert len({item["slot"] for item in items.values()}) == len(items)
    commands: dict[str, Any] = _settings("zMenu/commands/profil.yml")
    (action,) = commands["commands"]["profil"]["actions"]
    assert action["commands"] == ["execute as %player% at @s run function minijeux:profil/ouvre"]


def test_a_race_that_starts_leaves_the_others_alone() -> None:
    """Two races at once: the tag of who arrived was taken off everywhere."""
    for arena in ("jump", "dropper"):
        assert "tag @a remove mj_arrive" not in _function(f"{arena}/depart")
