"""The arenas nobody plays in are not loaded: they wake up when somebody asks for one (ADR 0099)."""

import json
import re
from functools import cache

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack

BUNDLE = minigames_bundle()
ARENAS = [*(game.id for game in BUNDLE.games), *(room for room, _ in BUNDLE.rooms)]
every = pytest.mark.parametrize("arena", ARENAS)
STORE = "minijeux:veille"
Area = tuple[int, int, int, int]


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


@cache
def _row(arena: str) -> tuple[int, list[tuple[int, int]], list[Area]]:
    """What the game knows of an arena: its number, the grid, the strips, in chunks."""
    line = re.search(
        rf"^data modify storage {STORE} a\.{arena} set value (\{{.*\}})$",
        _function("veille/remise"),
        re.M,
    )
    assert line, arena
    row = json.loads(line[1])
    assert row["i"] == arena
    grid = [(spot["x"] >> 4, spot["z"] >> 4) for spot in row["g"]]
    strips = [(r["x"] >> 4, r["z"] >> 4, r["u"] >> 4, r["v"] >> 4) for r in row["r"]]
    return row["n"], grid, strips


def _chunks(arena: str) -> set[tuple[int, int]]:
    return {
        (x, z)
        for x1, z1, x2, z2 in _row(arena)[2]
        for x in range(x1, x2 + 1)
        for z in range(z1, z2 + 1)
    }


def test_nothing_is_loaded_at_rest_but_the_lobby() -> None:
    pack = _data_pack()
    users = {path for path, text in pack.items() if re.search(r"\bforceload add\b", text)}
    allowed = r"function/(construire|pose/ouvre_\w+|veille/(ticket|bande))\.mcfunction"
    assert all(re.fullmatch(allowed, path) for path in users), users
    lobby = re.findall(r"^.*forceload add.*$", _function("construire"), re.M)
    assert len(lobby) == 1 and not lobby[0].startswith("execute")
    x, z, x2, z2 = map(int, lobby[0].split()[2:])
    assert ((x2 >> 4) - (x >> 4) + 1) * ((z2 >> 4) - (z >> 4) + 1) < 300


def test_every_start_puts_the_arenas_to_sleep() -> None:
    """Older servers kept 6,000 chunks loaded: the first start after the update lets them go."""
    lines = _function("veille/remise").splitlines()
    assert "execute in minijeux:arenes run forceload remove all" in lines
    assert f"data modify storage {STORE} file set value []" in lines
    # someone may be there: the data pack was loaded again during a game
    assert lines[-1] == "execute as @a[scores={mj_lieu=1..}] run function minijeux:veille/ici"
    charge = _function("charge").splitlines()
    call = charge.index("function minijeux:veille/remise")
    assert call > charge.index("scoreboard objectives add mj_lieu dummy")
    assert call > charge.index("scoreboard players set #100 mj_n 100")
    assert "function minijeux:charge" in _function("fini").splitlines()  # after a drawing too


@every
def test_an_arena_wakes_up_whole(arena: str) -> None:
    number, grid, strips = _row(arena)
    assert number == ARENAS.index(arena) + 1
    chunks = _chunks(arena)
    assert 20 <= len(chunks) <= 450
    assert all((x2 - x1 + 1) * (z2 - z1 + 1) <= 256 for x1, z1, x2, z2 in strips)
    assert len(chunks) == sum((x2 - x1 + 1) * (z2 - z1 + 1) for x1, z1, x2, z2 in strips)
    # a loaded chunk has its neighbours read in the background, two chunks away
    near = {(x + a, z + b) for x, z in grid for a in range(-2, 3) for b in range(-2, 3)}
    assert chunks <= near
    assert set(grid) <= chunks
    assert len(grid) <= len(chunks) / 7
    assert (
        f"scoreboard players set #{arena}_veille mj_n 0" in _function("veille/remise").splitlines()
    )


def test_two_arenas_never_share_a_chunk() -> None:
    """One that goes to sleep would unload the other."""
    seen: set[tuple[int, int]] = set()
    for arena in ARENAS:
        assert not seen & _chunks(arena), arena
        seen |= _chunks(arena)


def test_waking_up_is_spread_over_ticks() -> None:
    tick = _function("tick").splitlines()
    assert f"execute if data storage {STORE} file[0] run function minijeux:veille/pas" in tick
    assert _function("veille/grille").count("function minijeux:veille/ticket") <= 3
    assert _function("veille/bandes").count("function minijeux:veille/bande ") <= 2
    step = _function("veille/pas").splitlines()
    # one kind of work in a tick, for one arena
    first = f"execute if data storage {STORE} file[0]"
    assert [line for line in step if "veille/grille" in line or "veille/bandes" in line] == [
        f"{first}.g[0] run return run function minijeux:veille/grille",
        f"{first}.r[0] run return run function minijeux:veille/bandes",
    ]


def test_nobody_enters_a_sleeping_arena_from_a_menu() -> None:
    """Every way in goes through « veille/entre », which waits until the arena is awake."""
    opened = {path for path, text in _data_pack().items() if re.search(r'menu:"mj_entrer_', text)}
    assert opened == {
        "function/veille/entre.mcfunction",
        "function/veille/attend_i.mcfunction",
    }
    enter = _function("veille/entre").splitlines()
    wakes = next(k for k, line in enumerate(enter) if "veille/reveille" in line)
    asks = next(k for k, line in enumerate(enter) if "_veille mj_n matches 2" in line)
    assert wakes < asks and "mj_entrer_$(i)" in enter[asks]
    used = {
        found
        for text in _data_pack().values()
        for found in re.findall(r'function minijeux:veille/entre \{i:"(\w+)"\}', text)
    }
    assert used == set(ARENAS)


@every
def test_a_game_never_starts_on_half_a_map(arena: str) -> None:
    """Who types the command of the arena does not wait: the rest of the map is loaded at once."""
    lines = _function(f"phase/{arena}_1").splitlines()
    guard = lines.index(
        f"execute unless score #{arena}_veille mj_n matches 2 run function minijeux:veille/vite"
        f" with storage {STORE} a.{arena}"
    )
    ready = f"function minijeux:{arena}/pret"
    assert ready not in lines or guard < lines.index(ready)
    # and whoever is there wakes it, however they came
    assert f'function minijeux:veille/reveille {{i:"{arena}"}}' in _function(f"entre/{arena}")


@every
def test_an_arena_falls_asleep_after_a_minute_alone(arena: str) -> None:
    assert (
        f"execute if score #{arena}_veille mj_n matches 2 run function minijeux:veille/compte"
        f" with storage {STORE} a.{arena}" in _function(f"arene/{arena}_sec").splitlines()
    )


def test_what_keeps_an_arena_awake() -> None:
    """A game or its end, who is there or on their way, who wants to play again."""
    count = _function("veille/compte")
    stays = count.splitlines()[0]
    assert "unless score #$(i)_p mj_n matches 1..3" in stays
    assert "unless entity @a[tag=mj_$(i)]" in stays
    for score in ("mj_lieu", "mj_encore", "mj_attend", "mj_va"):
        assert f"unless entity @a[scores={{{score}=$(n)}}]" in stays, score
    assert "unless entity @a[scores={mj_lieu=$(s)}]" in stays  # from the balcony
    assert all(
        json.loads(row)["s"] == 1000 + json.loads(row)["n"]
        for row in re.findall(r"a\.\w+ set value (\{.*\})$", _function("veille/remise"), re.M)
    )
    assert "scoreboard players set #$(i)_veille_t mj_n 60" in count


def test_an_arena_being_drawn_is_never_unloaded() -> None:
    """A drawing holds the chunks it works on: an arena that falls asleep would let them go."""
    alone = _function("veille/seule").splitlines()
    drawn = re.search(r"scoreboard players set #carte mj_n (\d+)", _function("fini"))
    assert drawn
    assert alone[0] == f"execute unless score #carte mj_n matches {drawn[1]} run return 0"


@every
def test_the_signs_of_an_arena_are_put_when_it_wakes(arena: str) -> None:
    """A summon where the world is not loaded does nothing: each stands inside its own arena."""
    text = _function(f"deco/{arena}")
    chunks = _chunks(arena)
    spots = re.findall(r"summon \w+ (-?[\d.]+) -?[\d.]+ (-?[\d.]+) ", text)
    for x, z in spots:
        assert (int(float(x) // 16), int(float(z) // 16)) in chunks, (x, z)
    assert "execute in minijeux:arenes run summon" not in _function("deco")


def test_the_signs_are_renewed_once_after_an_update() -> None:
    awake = _function("veille/eveillee")
    assert (
        "$execute unless score #$(i)_veille_d mj_n = #deco mj_n run function minijeux:deco/$(i)"
        in awake
    )
    assert "$scoreboard players operation #$(i)_veille_d mj_n = #deco mj_n" in awake
    assert "scoreboard players add #deco mj_n 1" in _function("deco").splitlines()
    # the lobby only takes away its own: an awake arena would lose its signs
    gone = [line for line in _function("deco").splitlines() if "tag=mj_deco]" in line]
    assert not gone
    assert "execute in minecraft:overworld as @e[tag=mj_deco,distance=0..]" in _function("deco")


def test_a_map_is_made_ready_before_the_click_when_one_can_guess() -> None:
    """The gate of a game that has a single map wakes it; that of a duel, its first free room."""
    gate = _function("accueil/clic_interaction")
    assert 'veille/reveille {i:"imposteur"}' in gate
    assert gate.index("salon/rush/fenetre") < gate.index("salon/rush/prepare")  # it counts first
    free = _function("salon/rush/prepare").splitlines()
    assert len(free) == 3
    assert all("_p mj_n matches 0" in line and "return run" in line for line in free)
    assert 'veille/reveille {i:"imposteur"}' in _function("soiree/aller_imposteur")


def test_the_scores_of_the_sleep_belong_to_it() -> None:
    """BedWars counts its events in « #bedwars_ev »: the same name once made it sleep in a game."""
    writes = re.compile(
        r"(?:players (?:set|add|remove|operation|reset)|store \w+ score) #\S+_veille(?:_\w)? "
    )
    writers = {path for path, text in _data_pack().items() if writes.search(text)}
    assert writers == {
        f"function/veille/{name}.mcfunction"
        for name in ("reveille", "eveillee", "compte", "seule", "remise")
    }


def test_minecontrol_can_tell_who_is_awake_and_how_long_it_took() -> None:
    """Two lists, whatever the number of arenas: one question each (ADR 0104)."""
    wakes, awake = _function("veille/reveille"), _function("veille/eveillee").splitlines()
    assert f'$data modify storage {STORE} debout append value {{i:"$(i)"}}' in wakes
    assert wakes.index("matches 1..2 run return 0") < wakes.index("debout append")  # only once
    assert f'$data remove storage {STORE} debout[{{i:"$(i)"}}]' in _function("veille/seule")
    assert "$stopwatch restart minijeux:$(i)" in wakes
    measured = awake.index(
        "$execute store result score #veille_ms mj_n run stopwatch query minijeux:$(i) 1000"
    )
    assert f'{STORE} reveils append value {{i:"$(i)",ms:0}}' in awake[measured + 2]
    assert awake[-1].endswith(f"run data remove storage {STORE} reveils[0]")  # it never grows
    for name in ("debout", "reveils"):
        assert f"data modify storage {STORE} {name} set value []" in _function("veille/remise")
