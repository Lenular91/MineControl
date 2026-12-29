"""The profile of a player: games, wins, records, achievements and rewards (ADR 0079)."""

import io
import re
import zipfile
from typing import Any

import pytest
from test_minigames_create import _data_pack, _players_pack, _settings
from test_minigames_groups import _changes

from minecontrol.services.minigames import minigames_bundle

BUNDLE = minigames_bundle()
GAMES = [game.id for game in BUNDLE.games]
ROOMS = dict(BUNDLE.rooms)
ARENAS = [*GAMES, *ROOMS]
TOGETHER = ("hanako", "kamikakushi")  # everybody on the same side
FOUNDERS = (199, 299, 399)  # the title, the trail and the victory effect of the founder
IS_FOUNDER = "if score @s mj_titre matches 1"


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
        ("profil_parures", "ouvre_parures"),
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
    for window in ("profil", "profil_succes", "profil_recompenses", "profil_parures"):
        assert _orders(window)
        for order in _orders(window):
            assert str(order) in runs, order
    for order, run in runs.items():
        if int(order) > 100 and int(order) not in FOUNDERS:
            text = _function(run.removeprefix("minijeux:"))
            assert "execute unless entity @s[advancements={minijeux:succes/" in text.splitlines()[0]


def test_a_reward_never_changes_a_game() -> None:
    """Particles and sounds: nothing that moves, hurts, hides or gives."""
    for name in _names():
        if re.match(r"profil/(trainee|effet)_", name):
            for line in _function(name).splitlines():
                run = line.rsplit(" run ", 1)[-1]
                assert run.startswith(("particle ", "playsound ")), (name, line)


def test_what_the_founder_wears_is_refused_to_everybody_else() -> None:
    asked = _profile("demande")
    for order in FOUNDERS:
        (run,) = re.findall(
            rf"#q mj_n matches {order} run return run function minijeux:(\S+)", asked
        )
        first = _function(run).splitlines()[0]
        assert first.startswith(
            "execute unless score @s mj_titre matches 1 run return run tellraw @s"
        )


def test_only_the_founder_sees_that_these_rewards_exist() -> None:
    assert not set(_orders("profil_recompenses")) & set(FOUNDERS)
    assert set(_orders("profil_parures")) == set(_orders("profil_recompenses")) | set(FOUNDERS)
    opened = [line for line in _profile("recompenses").splitlines() if "profil/parures" in line]
    assert len(opened) == 1 and opened[0].startswith(f"execute {IS_FOUNDER} run return run ")


def test_who_is_no_longer_the_founder_loses_what_only_they_wear() -> None:
    second = _profile("seconde")
    for score in ("mj_honneur", "mj_trainee", "mj_effet"):
        (line,) = (
            line for line in second.splitlines() if f"{score}=99" in line and "destitue" in line
        )
        assert "unless score @s mj_titre matches 1" in line
        assert re.search(rf"if score @s {score} matches 99 run .*{score}", _profile("destitue"))


def test_the_founder_takes_each_one_off_by_choosing_it_again() -> None:
    """The title they had before comes back; there is no other trail or effect behind."""
    title = _profile("titre_99")
    assert (
        "if score @s mj_honneur matches 99 run return run function minijeux:profil/titre_avant"
        in title
    )
    assert "scoreboard players operation @s mj_honneur = @s mj_pr_avant" in _profile("titre_avant")
    assert "scoreboard players operation @s mj_pr_avant = @s mj_honneur" in title
    for kind, score in (("trainee", "mj_trainee"), ("fete", "mj_effet")):
        text = _profile(f"choisit_{kind}_99")
        assert f"scoreboard players set @s {score} 99" in text
        assert f"scoreboard players set @s {score} 0" in text


def test_the_founders_rewards_never_change_a_game() -> None:
    """Pictures and sounds, two dragons and a crown that are only drawn: they go with the effect."""
    drawn = [name for name in _names() if re.match(r"profil/sacre_\d+$", name)]
    assert len(drawn) > 50
    for name in drawn:
        for line in _function(name).splitlines():
            run = line.rsplit(" run ", 1)[-1]
            if run.startswith(("particle ", "playsound ")):
                continue
            if run.startswith("function "):  # a picture of the wave of the dragons
                assert re.search(r"tag=mj_pr_dragon\] run function minijeux:profil/onde_\d$", line)
                continue
            assert "mj_pr_sacre" in line or "mj_pr_racine" in line, (name, line)
            assert run.startswith(("summon item_display ", "tp @s ", "rotate @s ", "kill @e[")), (
                line
            )
    gone = "kill @e[type=item_display,tag=mj_pr_sacre]"
    last = max(drawn, key=lambda n: int(n.rsplit("_", 1)[1]))
    assert gone in _function(last)
    assert gone in _profile("seconde")  # who leaves in the middle


def test_the_crown_is_brought_by_two_dragons() -> None:
    """Sculpted: every link has its model, moves with the wave, and goes with the rest."""
    first = _profile("sacre_0") + "".join(
        _profile(name.removeprefix("profil/")) for name in _names() if "profil/sacre_" in name
    )
    made = {line for line in first.splitlines() if "summon item_display" in line}
    assert len(made) == 3
    models = {m for line in made for m in re.findall(r"minijeux:monstre/(\w+)", line)}
    assert {name.rsplit("_", 1)[0] for name in models} == {"dragon_or", "dragon_rose", "couronne"}
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as pack:
        assert {f"assets/minijeux/items/monstre/{name}.json" for name in models} <= set(
            pack.namelist()
        )
    for line in made:
        tags = re.findall(r"Tags:\[([^\]]*)\]", line)
        assert all('"mj_pr_sacre"' in found for found in tags)
    dragons = [line for line in made if '"mj_pr_dragon"' in line]
    for line in dragons:
        links = re.findall(r'"mj_pr_l(\d+)"', line)
        assert len(links) == len(set(links)) > 15
        for name in (n for n in _names() if re.match(r"profil/onde_\d$", n)):
            assert re.findall(r"tag=mj_pr_l(\d+)\]", _function(name)) == links


def test_the_founders_wings_follow_them_and_go_with_them() -> None:
    """A model without a body: two wings of two bones each and a tail, that rest, open and beat."""
    wings, root = _profile("ailes"), "@e[type=item_display,tag=mj_pr_aile,tag=mj_mo,limit=1]"
    (made,) = (line for line in wings.splitlines() if "summon item_display" in line)
    assert made.startswith(f"execute unless entity {root} ")
    bones = set(re.findall(r'"mj_pr_aile","mj_mo_os","mj_mo_(\w+)"', made))
    assert bones == {"queue", "aile_g", "aile_d", "bout_g", "bout_d"}
    label = re.findall(r'"mj_mo","mj_mo_(ailes_\w+)"', made)[0]
    assert {f"function/modele/{label}/{m}.mcfunction" for m in ("repos", "marche", "court")} <= set(
        _data_pack()
    )
    assert any(f"as {root} run tp @s ~ ~ ~ ~ ~" in line for line in wings.splitlines())
    # nobody wears them any more, or their owner left the lobby: gone in two ticks
    assert "scoreboard players set #pr_vol mj_n 2" in wings
    gone = "kill @e[type=item_display,tag=mj_pr_aile]"
    assert any(
        "#pr_vol mj_n matches 0 run " + gone in line for line in _function("tick").splitlines()
    )
    assert any(
        "#pr_vol mj_n matches ..0 run " + gone in line for line in _profile("seconde").splitlines()
    )


def test_the_founders_effect_ends_before_the_players_leave() -> None:
    (length,) = re.findall(
        r"mj_effet matches 99 run scoreboard players set @s mj_pr_fete (\d+)", _profile("fete")
    )
    assert int(length) <= 6 * 20  # the shortest end of a game


def test_the_founders_title_shines() -> None:
    """The same letters in every picture, never the same colours twice in a row."""
    frames = [
        _profile(f"eclat_{k}") for k in range(len([n for n in _names() if "profil/eclat_" in n]))
    ]
    assert len(frames) > 10
    words = {"".join(re.findall(r'"?text"?: ?"([^"]*)"', frame)) for frame in frames}
    assert words == {"Shogun de Hanami"}
    assert len(set(frames)) == len(frames)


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
