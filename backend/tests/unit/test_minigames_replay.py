"""Playing the same map again at once: no wait, a click or /rejouer (ADR 0094)."""

import re

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_games import EXPECTED
from support.minigames_pack import _data_pack, _settings

BUNDLE = minigames_bundle()
ARENAS = [*(game.id for game in BUNDLE.games), *(room for room, _ in BUNDLE.rooms)]
RACES = {game for game, told in EXPECTED.items() if told.race}
GAME = dict(BUNDLE.rooms) | {game.id: game.id for game in BUNDLE.games}
FIGHTS = {game for game, told in EXPECTED.items() if told.fight}


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _seconds(text: str) -> int:
    assert text.endswith("s")
    return int(text[:-1])


@pytest.mark.parametrize("arena", ARENAS)
def test_an_arena_opens_again_at_once(arena: str) -> None:
    """It stayed closed for five seconds after everybody had left."""
    phases = _settings(f"ArenaSpleef/arenas/{arena}.yml")["phases"]
    if GAME[arena] not in ("tnt_run", "spleef"):  # there, players read who won during that time
        assert _seconds(phases["victory"]["duration"]) == 1  # the plugin stops at zero


@pytest.mark.parametrize("arena", ARENAS)
def test_races_start_faster_the_others_keep_the_time_to_gather(arena: str) -> None:
    countdown = _seconds(
        _settings(f"ArenaSpleef/arenas/{arena}.yml")["phases"]["countdown"]["countdown-time"]
    )
    assert countdown == (10 if GAME[arena] in RACES else 20)
    assert f"set #{arena}_s mj_n {countdown + 1}\n" in _function(f"phase/{arena}_1")


def _table() -> list[dict[str, str]]:
    """What the functions know of each arena, at the index of its number."""
    (line,) = [
        line
        for line in _function("charge").splitlines()
        if line.startswith("data modify storage minijeux:rejouer a set value ")
    ]
    rows = line.split(" a set value [", 1)[1].rstrip("]").split("},{")
    return [
        {k: v.strip('"') for k, v in re.findall(r'(\w+):("[^"]*"|\w+)', row.strip("{}"))}
        for row in ("{" + rows[0]).split(",{") + rows[1:]
    ]


def _told(name: str, arena: str) -> str:
    """A function of the table, for one arena."""
    text = _function(f"rejouer/{name}")
    for key, value in _table()[ARENAS.index(arena) + 1].items():
        text = text.replace(f"$({key})", value.removesuffix("b") if key == "course" else value)
    return text


@pytest.mark.parametrize("arena", ARENAS)
def test_the_table_knows_each_arena(arena: str) -> None:
    row = _table()[ARENAS.index(arena) + 1]
    game = GAME[arena]
    assert (row["i"], row["n"]) == (arena, str(ARENAS.index(arena) + 1))
    assert row["course"] == ("1b" if game in RACES else "0b")
    # who comes once it has started: a race and the two first games are closed
    assert row["plein"] == ("2" if game in RACES | {"tnt_run", "spleef"} else "9")
    pack = _data_pack()
    for key in ("va", "compte", "ouvert", "sort"):
        assert f"function/{row[key]}.mcfunction" in pack, row[key]
    enters = _told("entre", arena) if row["va"] == "rejouer/entre" else _function(row["va"])
    if f"function minijeux:places/{arena}/un" in enters:  # its places are counted first
        enters = _function(f"places/{arena}/un")
    assert f'veille/entre {{i:"{arena}"}}' in enters
    own = f"function/{arena}/sortie.mcfunction" in pack
    assert row["sort"] == ("rejouer/sort" if own else "rejouer/oui")


@pytest.mark.parametrize("arena", ARENAS)
def test_the_end_of_a_game_offers_to_play_again(arena: str) -> None:
    number = ARENAS.index(arena) + 1
    lines = _function(f"phase/{arena}_3").splitlines()
    told = next(k for k, line in enumerate(lines) if "rejouer/fini" in line)
    # once: the arena tells its end a second time when everybody has left
    assert lines[told] == (
        f"execute unless score #{arena}_p mj_n matches 3 run function minijeux:rejouer/fini"
        f" {{n:{number}}}"
    )
    assert told < next(k for k, line in enumerate(lines) if f"set #{arena}_p mj_n 3" in line)


def test_no_condition_gives_an_argument_to_a_function() -> None:
    """The game refuses the whole function: a gate would no longer answer."""
    for path, text in _data_pack().items():
        assert not re.search(r"(?:if|unless) function \S+ (?:\{|with )", text), path


def test_the_offer_is_a_click() -> None:
    offer = _function("rejouer/fini")
    assert "@a[scores={mj_lieu=$(n)}] mj_derniere $(n)" in offer
    (order,) = re.findall(r'"command": "trigger mj_carte set (\d+)"', offer)
    answers = _function("carte/demande")
    assert f"matches {order} run return run function minijeux:rejouer/demande" in answers


@pytest.mark.parametrize("arena", ARENAS)
def test_nobody_enters_a_map_still_closing_or_taken(arena: str) -> None:
    text = _told("va", arena)
    before = text[: text.index(f"function minijeux:{_table()[ARENAS.index(arena) + 1]['va']} ")]
    assert f"if score #{arena}_p mj_n matches 3 run return" in before
    assert f'function minijeux:rejouer/ferme {{i:"{arena}"}}\n' in before
    assert "execute if score #ferme mj_n matches 1 run return 0" in before
    if GAME[arena] in RACES:
        assert f"if score #{arena}_p mj_n matches 2 run return run" in before
    # counted from the moment when it is seen empty
    first = _function(f"phase/{arena}_0").splitlines()
    noted = next(k for k, line in enumerate(first) if f"#{arena}_fin mj_n run time query" in line)
    assert f"if score #{arena}_p mj_n matches 2..3 " in first[noted]
    assert noted < first.index(f"scoreboard players set #{arena}_p mj_n 0")
    assert _function("rejouer/ferme").splitlines()[-1].endswith("matches 0..21")


def test_when_all_want_to_play_again_nobody_waits() -> None:
    inside = _function("rejouer/dedans").splitlines()
    out = next(k for k, line in enumerate(inside) if "$(sort)" in line)
    others = "$execute if entity @a[scores={mj_lieu=$(n)},tag=!mj_encore] run return 0"
    assert others in inside[:out]
    assert "$execute unless score #$(i)_p mj_n matches 3 run return 0" in inside[:out]
    leaves = _function("rejouer/sort").splitlines()
    # the exit planned eight seconds after the end would throw them out of the next game
    cleared = leaves.index(
        "$execute in minecraft:overworld run schedule clear minijeux:$(i)/sortie"
    )
    assert cleared < leaves.index("$function minijeux:$(i)/sortie")


def test_a_wish_does_not_last() -> None:
    """Whoever goes elsewhere, or waits too long, is not sent back later."""
    waiting = _function("rejouer/attend").splitlines()
    assert waiting[0] == (
        "execute if score @s mj_lieu matches 1..999 unless score @s mj_lieu = @s mj_encore"
        " run return run function minijeux:rejouer/oublie"
    )
    assert any(re.search(r"mj_enc_t matches \d+\.\. .*rejouer/laisse", line) for line in waiting)
    assert "tag=mj_rejoue,scores={mj_lieu=0}] remove mj_rejoue" in _function("seconde")
    for path, text in _data_pack().items():  # an evening led from MineControl decides for all
        if re.match(r"function/soiree/(aller_|rappel)", path):
            assert "scoreboard players set @a mj_encore 0\n" in text, path


def test_the_command_does_the_same_as_the_click() -> None:
    command = _settings("zMenu/commands/hub.yml")["commands"]["rejouer"]
    assert command["command"] == "rejouer"
    (action,) = command["actions"]
    assert action["commands"] == ["execute as %player% at @s run function minijeux:rejouer/demande"]


def test_a_map_that_opens_lets_in_who_waits_for_it() -> None:
    """The gate said to try again a few seconds later."""
    for text in _data_pack().values():
        assert "réessaie dans quelques secondes" not in text
    line = next(
        line
        for line in _function("carte/dropper/va_dropper_m2").splitlines()
        if "if score #dropper_m2_p mj_n matches 3 " in line
    )
    number = ARENAS.index("dropper_m2") + 1
    assert line.endswith(f"run return run function minijeux:rejouer/file {{n:{number}}}")
    assert "$scoreboard players set @s mj_encore $(n)" in _function("rejouer/file")


def test_the_founder_replays_a_race_without_the_countdown() -> None:
    """Only them: starting early is a command for operators. And only if all came back together."""
    (line,) = [k for k in _function("seconde").splitlines() if "rejouer/lance" in k]
    assert "mj_titre=1" in line and "tag=mj_rejoue" in line
    ready = _function("rejouer/pret").splitlines()
    assert "$execute unless score #$(i)_p mj_n matches 1 run return 0" in ready
    assert "$execute if entity @a[scores={mj_lieu=$(n)},tag=!mj_rejoue] run return 0" in ready
    assert ready[-1] == '$function minijeux:menu {menu:"mj_lancer_$(i)"}'
    back = _function("rejouer/arrive")
    assert "if entity @s[tag=mj_ensemble] run scoreboard players set #a mj_n $(course)" in back


# --------------------------------------------------------------------------- the titles


def test_no_title_under_the_names_while_players_fight() -> None:
    """The line takes room even when it is empty: the game only forgets it when nothing is shown."""
    seconds = _function("profil/seconde").splitlines()
    hide = "scoreboard objectives setdisplay below_name"
    (hidden,) = [line for line in seconds if line.endswith(f"run {hide}")]
    (shown,) = [line for line in seconds if line.endswith(f"run {hide} mj_nom")]
    assert hidden.startswith("execute if score #combat mj_n matches 2..")
    assert shown.startswith("execute unless score #combat mj_n matches 2..")
    count = next(line for line in seconds if "store result score #combat" in line)
    assert count.endswith("if entity @a[tag=mj_pv]")  # who fights: in every PvP game
    for arena in ARENAS:
        if GAME[arena] in FIGHTS:
            assert "tag @s add mj_pv\n" in _function(f"{arena}/rejoue") + "\n"


def test_every_wish_starts_from_a_known_score() -> None:
    loaded = _function("charge")
    for name in ("mj_encore", "mj_derniere", "mj_enc_t", "mj_enc_e"):
        assert f"scoreboard objectives add {name} dummy" in loaded


def test_leaving_before_the_end_cancels_the_wish() -> None:
    """/rejouer during a game, then /hub: the player was sent back into the game they had left."""
    hub = _settings("zMenu/commands/hub.yml")["commands"]["hub"]["actions"]
    assert hub[0]["commands"] == [
        "execute as %player% run function minijeux:rejouer/quitte"
    ]  # before the way out: they are still in the arena
    assert hub[1]["type"] == "player_command"
    leaving = _function("rejouer/quitte").splitlines()
    assert "run return run function minijeux:rejouer/part" in leaving[0]
    assert leaving[-1] == "function minijeux:rejouer/oublie"  # in the lobby as well
    # once the game is over, they only go out a little faster
    assert "_p mj_n matches 0..2 run function minijeux:rejouer/oublie" in _function(
        "rejouer/change"
    )
