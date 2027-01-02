"""What the server does at each tick and each second must not grow with the arenas (ADR 0100)."""

import json
import re

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import SHARED, _data_pack, _packed, shipped

BUNDLE = minigames_bundle()
GAMES = [game.id for game in BUNDLE.games]
ARENAS = [*GAMES, *(room for room, _ in BUNDLE.rooms)]
LOBBY, MAPS = "execute in minecraft:overworld", "execute in minijeux:arenes"
every = pytest.mark.parametrize("arena", ARENAS)


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _commands(name: str) -> list[str]:
    return [line for line in _function(name).splitlines() if line and not line.startswith("#")]


@pytest.mark.parametrize(("name", "most"), [("tick", 50), ("seconde", 60)])
def test_nothing_that_always_runs_names_an_arena(name: str, most: int) -> None:
    """A game or a map more costs nothing while nobody plays it."""
    lines = _commands(name)
    assert len(lines) <= most
    named = re.compile(rf"\bmj_({'|'.join(ARENAS)})\b|#({'|'.join(ARENAS)})(_\w+)? ")
    assert not [line for line in lines if named.search(line)]


def test_only_the_arenas_that_are_awake_work() -> None:
    calls = re.findall(
        r"^execute if score #(\w+)_veille mj_n matches 1\.\. run"
        r" function minijeux:arene/(\w+)_tic$",
        _function("arene/tic"),
        re.M,
    )
    assert calls == [(arena, arena) for arena in ARENAS]
    for name, caller in (("tic", "tick"), ("seconde", "seconde")):
        guard = f"execute if score #eveillees mj_n matches 1.. run function minijeux:arene/{name}"
        assert guard in _commands(caller)


def test_the_arenas_share_out_the_ticks_of_a_second() -> None:
    """All of them did their work of the second in the same tick, felt when several played."""
    at = {}
    for arena in ARENAS:
        (tick,) = re.findall(
            rf"^execute if score #t mj_n matches (\d+) run function minijeux:arene/{arena}_sec$",
            _function(f"arene/{arena}_tic"),
            re.M,
        )
        at[arena] = int(tick)
    assert set(at.values()) == set(range(20))
    assert max(list(at.values()).count(tick) for tick in range(20)) <= len(ARENAS) // 20 + 1


def test_the_awake_arenas_are_counted_again_each_second() -> None:
    """A count kept up to date by hand could drift, and an arena would then stop for good."""
    lines = _commands("arene/seconde")
    assert lines[0] == "scoreboard players set #eveillees mj_n 0"
    for k, arena in enumerate(ARENAS, 1):
        counted = f"execute if score #{arena}_veille mj_n matches 1.. run scoreboard players add"
        assert lines[k] == f"{counted} #eveillees mj_n 1"
    # and an arena that wakes up works at once
    assert "scoreboard players set #eveillees mj_n 1" in _function("veille/reveille")


def test_a_start_of_the_server_tidies_every_arena_once() -> None:
    """After a crash an arena may still think that a game goes on: asleep, it would never end."""
    assert "scoreboard players set #reprise mj_n 1" in _commands("veille/remise")
    assert "execute if score #reprise mj_n matches 1 run function minijeux:arene/reprise" in (
        _commands("seconde")
    )
    lines = _commands("arene/reprise")
    assert lines[0] == "scoreboard players set #reprise mj_n 0"
    assert lines[1:-1] == [
        f"execute unless score #{arena}_veille mj_n matches 1.. run"
        f" function minijeux:arene/{arena}_sec"
        for arena in ARENAS
    ]
    assert lines[-1] == "scoreboard players set #eveillees mj_n 1"  # the totals of the lobby


@every
def test_an_arena_keeps_its_clock_and_its_phases(arena: str) -> None:
    second = _function(f"arene/{arena}_sec")
    assert f"scoreboard players remove #{arena}_s mj_n 1" in second
    for phase in range(4):
        assert f"function minijeux:hud/{arena}_{phase} with storage" in second
    assert f"function minijeux:veille/compte with storage minijeux:veille a.{arena}" in second


@every
def test_only_an_arena_in_use_counts_who_plays(arena: str) -> None:
    line = f"execute if score #{arena}_p mj_n matches 2 run function minijeux:profil/joue_{arena}"
    assert line in _commands(f"arene/{arena}_sec")
    assert "profil/joue_" not in _function("profil/seconde")


def test_a_click_on_a_character_is_told_by_the_game() -> None:
    """Reading 25 characters four times in each tick was two thirds of the work at rest."""
    pack = _data_pack()
    assert "data entity @s" not in pack["function/tick.mcfunction"]
    told = json.loads(pack["advancement/porte.json"])
    assert {way["trigger"] for way in told["criteria"].values()} == {
        "minecraft:player_interacted_with_entity",
        "minecraft:player_hurt_entity",
    }
    assert len(told["requirements"]) == 1  # one of them is enough
    assert told["rewards"] == {"function": "minijeux:accueil/clic"}
    click = _commands("accueil/clic")
    assert click[0] == "advancement revoke @s only minijeux:porte"
    assert [line.split(" run function ")[1] for line in click[1:]] == [
        "minijeux:accueil/clic_interaction",
        "minijeux:accueil/clic_attack",
    ]
    for way, who in (("interaction", "target"), ("attack", "attacker")):
        lines = _commands(f"accueil/clic_{way}")
        for game in GAMES:
            opens, *wakes = [k for k in lines if f"if entity @s[tag=mj_{game}] " in k]
            assert f" on {who} at @s run function minijeux:" in opens
            assert len(wakes) <= 1  # the map, unless one has to choose it first
            assert all(f" on {who} run function minijeux:" in line for line in wakes)
        assert lines[-1] == f"data remove entity @s {way}"


@every
def test_entering_an_arena_does_not_name_the_others(arena: str) -> None:
    lines = _commands(f"entre/{arena}")
    assert len(lines) <= 10
    # who is already there: they only came back into its box
    back = f"execute if entity @s[tag=mj_{arena}] run return run tag @s remove mj_hub"
    assert lines[0] == back
    assert "tag @s remove mj_hub" in lines
    assert f"tag @s add mj_{arena}" in lines
    assert "function minijeux:arene/aucune" in lines
    zone = rf"^execute if entity @s\[x=[^]]+\] run return run function minijeux:entre/{arena}$"
    assert re.search(zone, _function("arene/arrivee"), re.M)
    # from an arena to another without the lobby in between
    moved = rf"^execute in minijeux:arenes as @a\[distance=0\.\.,tag=mj_{arena},tag=!mj_hub\]"
    assert re.search(
        moved + r" unless entity @s\[x=.*add mj_hub$", _function(f"arene/{arena}_tic"), re.M
    )


def test_who_is_in_no_arena_has_a_mark() -> None:
    """Fifty-nine conditions told it before, 300 times: one tag does, whatever the maps."""
    tick = _commands("tick")
    lobby = f"{LOBBY} as @a[distance=0..,tag=!mj_hub] run function minijeux:sort"
    arena = f"{MAPS} as @a[distance=0..,tag=mj_hub] run function minijeux:arene/arrivee"
    assert lobby in tick and arena in tick
    leaves = _commands("sort")
    assert "tag @s add mj_hub" in leaves
    gone = _commands("arene/aucune")
    assert gone == [f"tag @s remove mj_{k}" for k in ARENAS]
    assert "function minijeux:arene/aucune" in leaves
    for path, text in _data_pack().items():
        assert "tag=!mj_tnt_run,tag=!mj_spleef" not in text, path
        assert "tag=!mj_vivant_tnt_run,tag=!mj_vivant_spleef" not in text, path


def test_a_title_of_the_lobby_is_written_when_it_changes() -> None:
    for game in GAMES:
        call = (
            f"execute unless score #{game}_tout mj_n = #{game}_tout_vu mj_n"
            f" run function minijeux:accueil/porte_{game}"
        )
        assert call in _commands("accueil/portes") and call in _commands(f"accueil/jeu_{game}")
        write = _commands(f"accueil/porte_{game}")
        assert any(f"tag=mj_titre_{game},limit=1] text set value" in line for line in write)
        # its chunk may still be read when the server starts: then it is written later
        assert write[-1] == (
            f"execute if entity @e[type=text_display,tag=mj_titre_{game},limit=1]"
            f" run scoreboard players operation #{game}_tout_vu mj_n = #{game}_tout mj_n"
        )
        forgotten = f"scoreboard players set #{game}_tout_vu mj_n -1"
        assert forgotten in _commands("deco") and forgotten in _commands("charge")


def test_the_lobby_rests_when_nobody_is_there() -> None:
    (second,) = [line for line in _commands("seconde") if "accueil/seconde" in line]
    assert second == (f"{LOBBY} if entity @a[distance=0..] run function minijeux:accueil/seconde")
    for name in ("mj_pnj", "mj_tourne_hub"):
        lines = [line for line in _commands("tick") if name in line]
        assert lines
        assert all("in minecraft:overworld if entity @a[distance=0..] as @e[" in k for k in lines)


def test_the_icons_of_the_lobby_turn_as_before_with_fewer_messages() -> None:
    """Three degrees in a tick. An order every five ticks, drawn over a little longer than that:
    the client always has the next one before it stops."""
    turns = [line for line in _commands("tick") if "tag=mj_tourne_hub" in line]
    assert [re.findall(r"#t mj_n matches (\d+) ", line) for line in turns] == [
        ["2"],
        ["7"],
        ["12"],
        ["17"],
    ]
    assert all(line.endswith("run tp @s ~ ~ ~ ~15 ~") for line in turns)
    icons = [line for line in _commands("deco") if "mj_tourne_hub" in line]
    assert len(icons) >= len(GAMES)
    assert all("teleport_duration:7" in line and "mj_spin" not in line for line in icons)


def test_who_is_where_is_found_at_once() -> None:
    """The player list: not by going through every arena, for each player, each second."""
    lines = _commands("statut")
    assert len(lines) <= 8
    assert any("unless score @s mj_lieu matches 1.. run return run" in line for line in lines)


def test_the_rooms_of_a_game_share_what_they_do() -> None:
    """Each command stays in the memory of the server, played or not: a room was a whole copy."""
    shared = [path for path in _packed() if path.startswith("function/partage/")]
    assert len(shared) > 400

    def lines(pack: dict[str, str]) -> int:
        return sum(text.count("\n") for path, text in pack.items() if path.startswith("function/"))

    assert lines(_packed()) < lines(_data_pack()) - 8_000
    halls = {arena: game for arena, game in BUNDLE.rooms} | {game: game for game in GAMES}
    users: dict[tuple[str, str], set[str]] = {}
    for text in _packed().values():
        for group, path, arena, _ in SHARED.findall(text):
            assert halls[arena] == halls[group]
            users.setdefault((group, path), set()).add(arena)
    # the game keeps the last eight readings of a macro: with more arenas it would read them again
    assert max(map(len, users.values())) <= 8


def test_what_is_shared_is_called_with_the_name_of_an_arena() -> None:
    """Something else that named such a function would find nothing, and nobody would hear of it."""
    called = re.compile(r"function minijeux:partage/\S+(.*)")
    for path, text in _packed().items():
        for rest in called.findall(text):
            assert re.fullmatch(
                r' \{i:"([a-z0-9_]+|\$\(i\))"(,[a-z]+:"(-?[\d.]+|\$\([a-z]+\))")*\}', rest
            ), (path, rest)
    names = {path.removeprefix("function/").removesuffix(".mcfunction") for path in _packed()}
    for path, text in _packed().items():
        for name in re.findall(r"function minijeux:([a-z0-9_/-]+)", text):
            assert name in names or "$(" in text, (path, name)


def test_what_minecontrol_and_the_arenas_call_stays_where_it_was() -> None:
    """MineControl, BattleArena and the windows name these functions: sharing never moves them."""
    names = {path.removeprefix("function/").removesuffix(".mcfunction") for path in _packed()}
    asked = {f"phase/{arena}_{phase}" for arena in ARENAS for phase in range(4)}
    asked |= {f"soiree/aller_{arena}" for arena in GAMES}
    asked |= {"soiree/rappel", "classement/maj", "records/reprend", "titres/maj", "profil/importe"}
    files = shipped()
    for path in files.namelist():
        if path.endswith((".yml", ".json")):
            text = files.read(path).decode("utf-8")
            asked |= set(re.findall(r"function minijeux:([a-z0-9_/]+)", text))
    assert asked <= names, sorted(asked - names)


def test_what_is_shared_receives_all_that_it_asks_for() -> None:
    """A macro called without one of its values does not run at all."""
    asks: dict[tuple[str, str], set[str]] = {}
    for path, text in _packed().items():
        if path.startswith("function/partage/"):
            _, _, group, rest = path.removesuffix(".mcfunction").split("/", 3)
            asks[group, rest] = {"i", *re.findall(r"\$\((\w+)\)", text)}
            for line in text.splitlines():
                assert line.startswith("$") == ("$(" in line), (path, line)
    calls = re.compile(r"function minijeux:partage/([a-z0-9_]+)/([a-z0-9_/-]+) \{([^}]*)\}$", re.M)
    for path, text in _packed().items():
        for group, rest, given in calls.findall(text):
            assert asks[group, rest] <= set(re.findall(r'(\w+):"', given)), (path, rest)


def test_a_victory_effect_only_reads_its_moment() -> None:
    """The wave tested 1,600 commands at each tick for each winner; what it shows is the same."""
    pack = _data_pack()
    for k in range(1, 7):
        lines = _commands(f"profil/effet_{k}")
        assert len(lines) <= 81
        for line in lines:
            if not line.startswith("execute if score @s mj_pr_fete matches "):
                continue
            called = re.fullmatch(r".* run function minijeux:(profil/effet_\w+)", line)
            if called:
                assert len(_commands(called[1])) > 1
                assert "mj_pr_fete" not in pack[f"function/{called[1]}.mcfunction"]
    wave = [line.split(" matches ")[1].split(" run ") for line in _commands("profil/effet_3")]
    assert dict(wave)["80"] == dict(wave)["40"]  # the second one is the first again


def test_nobody_keeps_the_right_to_fly_of_the_lobby() -> None:
    """Reading it means reading a whole player: not all of them, each second."""
    lines = [line for line in _commands("seconde") if line.endswith("function minijeux:sol")]
    flying, new, all_ = lines
    assert "predicate=minijeux:vole]" in flying and "nbt=" not in flying
    assert "unless items entity @s armor.chest elytra" in flying  # they glide, they do not fly
    assert "scores={mj_sol=1..},nbt={abilities:{mayfly:1b}}]" in new
    assert "if score #sol mj_n matches 10.. " in all_ and "nbt={abilities:{mayfly:1b}}]" in all_
    assert all("gamemode=adventure" in line for line in lines)
    for arena in ARENAS:
        assert "scoreboard players set @s mj_sol 5" in _commands(f"entre/{arena}")
