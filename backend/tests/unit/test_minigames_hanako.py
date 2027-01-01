"""Hanako, the frightening game of the minigames server (ADR 0074)."""

import itertools
import json
import re
import zipfile
from io import BytesIO

from support.minigames_pack import _data_pack, _players_pack, _settings

HOME = "minijeux:hanako"


def _function(name: str) -> str:
    return _data_pack()[f"function/hanako/{name}.mcfunction"]


type Point = tuple[float, ...]


def _ways() -> dict[tuple[int, int], list[tuple[Point, Point, int, int]]]:
    """(place, place wanted) -> each way out: before it, after it, the place there, what is left."""

    def point(text: str) -> Point:
        return tuple(float(v.rstrip("d")) for v in text.split(","))

    return {
        (int(a), int(b)): [
            (point(before), point(after), int(place), int(left))
            for before, after, place, left in re.findall(
                r"\{a:\[(.*?)\],b:\[(.*?)\],n:(\d+),p:-?\d+,r:(\d+)\}", found
            )
        ]
        for a, b, found in re.findall(
            r"suite\.z(\d+)_(\d+) set value (\[.*\])$", _function("carte"), re.M
        )
    }


def test_from_every_place_she_reaches_every_other_one() -> None:
    """Followed as the data pack does: the way out that leaves the least to walk."""
    ways = _ways()
    places = {a for a, _ in ways}
    assert len(places) == 37
    assert set(ways) == {(a, b) for a in places for b in places if a != b}

    def walk(p: Point, q: Point) -> float:
        return sum(abs(u - v) for u, v in zip(p, q, strict=True))

    doors = {(a, way[0]) for (a, _), found in ways.items() for way in found}  # where she comes in
    for start, entered in doors:
        for goal in places - {start}:
            here, spot, crossed = start, entered, 0
            while here != goal:
                _, spot, here, _ = min(
                    ways[here, goal], key=lambda way: walk(spot, way[0]) + way[3]
                )
                crossed += 1
                assert crossed < 16, (start, goal)


def _breathe(steps: str) -> tuple[list[int], list[int]]:
    """Plays « r »uns and « . » rests, one every four ticks: when one pants, and the breath left."""
    score, slowed, heard, left = {"breath": 120, "new": 0}, False, list[int](), list[int]()

    def one(command: str) -> bool:
        nonlocal slowed
        if command.startswith("playsound entity.player.breath"):
            heard.append(len(left))
        elif " modifier add " in command:
            done, slowed = not slowed, True
            return done
        elif " modifier remove " in command:
            slowed = False
        elif step := re.fullmatch(
            r"scoreboard players (add|remove|set) @s mj_hn_souffle (-?\d+)", command
        ):
            value = int(step[2])
            score["breath"] = {
                "add": score["breath"] + value,
                "remove": score["breath"] - value,
                "set": value,
            }[step[1]]
        else:
            raise AssertionError(command)
        return True

    def run(name: str) -> None:
        for line in _function(name).splitlines():
            command, kept = line, True
            while command.startswith("execute ") and kept:
                command = command.removeprefix("execute ")
                if test := re.match(r"if predicate minijeux:hn_(court|bouge) ", command):
                    kept = running
                elif test := re.match(
                    r"if score (@s mj_hn_souffle|#neuf mj_n) matches (-?\d+)?(\.\.)?(-?\d+)? ",
                    command,
                ):
                    value = score["breath" if test[1][0] == "@" else "new"]
                    low = int(test[2]) if test[2] else -999
                    high = int(test[4]) if test[4] else 999 if test[3] else low
                    kept = low <= value <= high
                elif test := re.match(r"store success score #neuf mj_n run ", command):
                    score["new"] = int(one(command[test.end() :]))
                    kept = False
                    continue
                else:
                    raise AssertionError(command)
                command = command[test.end() :]
                command = (
                    command.removeprefix("run ")
                    if command.startswith("run ")
                    else "execute " + command
                )
            if not kept:
                continue
            if command.startswith("return "):
                if command.startswith("return run function "):
                    run(command.rsplit("/", 1)[1])
                return
            one(command)

    for step in steps:
        running = step == "r"
        run("souffle")
        left.append(score["breath"])
    return heard, left


def test_out_of_breath_one_pants_without_a_machine_gun() -> None:
    """The sound started again five times a second for whoever kept running."""
    heard, _ = _breathe("r" * 90)
    assert heard[0] == 29  # as soon as the breath is gone, after six seconds
    assert len(heard) > 3  # and it goes on
    assert min(b - a for a, b in itertools.pairwise(heard)) * 4 >= 40  # two seconds


def test_the_breath_comes_back_as_fast_however_long_one_ran() -> None:
    for run in (30, 34, 39, 63):
        _, left = _breathe("r" * run + "." * 20)
        assert left[-1] >= 38


def test_a_stumble_does_not_make_one_pant_again() -> None:
    heard, _ = _breathe("r" * 30 + ".r" * 9)
    assert len(heard) == 1


def test_every_function_exists() -> None:
    """A call to a missing function stops the game without a word."""
    pack = _data_pack()
    for name, text in pack.items():
        if name.startswith("function/hanako/"):
            for called in re.findall(r"function minijeux:([\w/]+)", text):
                assert f"function/{called}.mcfunction" in pack, (name, called)


def test_one_can_play_alone() -> None:
    """The lock of the cell gives way when nobody can come, and only then."""
    lock = _function("serrure")
    assert (
        "if score #hanako_joue mj_n matches 2.. if score #hanako_e mj_n matches 1 run return 0"
        in lock
    )
    assert lock.rstrip().endswith("run function minijeux:hanako/libere")
    judge = _function("juge")
    assert "score #hanako_joue mj_n matches 2.. if score #libres mj_n matches 0" in judge


def test_caught_once_one_comes_back_the_second_time_it_is_over() -> None:
    lines = _function("choc").splitlines()
    assert lines[-2:] == [
        "execute if entity @s[tag=mj_hn_deja] run return run function minijeux:hanako/perdu",
        "function minijeux:hanako/cachot",
    ]
    assert "tag @s add mj_hn_deja" in _function("cachot")
    assert "gamemode spectator @s" in _function("sorti")


def test_leaving_the_school_wipes_nothing_out() -> None:
    """Found by a robot: a caught player who left and came back in the first minute was free."""
    lines = _function("arrive").splitlines()
    back = next(line for line in lines if line.endswith("function minijeux:hanako/rejoint"))
    assert "unless score @s mj_hn_capture matches 3" in back  # the lost ones only watch
    again = _function("rejoint")
    counted = next(line for line in again.splitlines() if "#hanako_joue" in line)
    assert counted.startswith("execute unless score @s mj_hn_capture matches 0.. run")
    assert again.index(counted) < again.index("hanako/entre")
    assert (
        "if score @s mj_hn_capture matches 1 run return run function minijeux:hanako/cachot"
        in again
    )
    assert "if score @s mj_hn_capture matches 2 run tag @s add mj_hn_deja" in again
    # Kept whatever the way out, and forgotten at the next game, even for who is away
    assert "mj_hn_capture" not in _function("vide") + _function("sort") + _function("oublie")
    draw = _function("tirage")
    assert draw.index("scoreboard players reset * mj_hn_capture") < draw.index("hanako/entre")


def test_a_doll_does_not_send_the_ghost_away() -> None:
    assert "hanako/disparait" in _function("par_elle")
    assert "hanako/disparait" not in _function("attrape") + _function("poupee_attrape")


def test_no_talisman_is_ever_lost() -> None:
    """Caught, its bearer drops it; when they leave the game, it comes back to the altar."""
    assert "function minijeux:hanako/lache" in _function("attrape")
    count = _function("compte")
    assert "+= @a[tag=mj_hn_vivant] mj_hn_ofuda" in count
    assert "run function minijeux:hanako/pose_ofuda" in count


def test_the_talismans_fit_in_the_school() -> None:
    draw = _function("tirage")
    total = [int(k) for k in re.findall(r"scoreboard players set #hanako_but mj_n (\d+)", draw)]
    wing = [int(k) for k in re.findall(r"scoreboard players set #hanako_aile mj_n (\d+)", draw)]
    assert total == sorted(total)
    assert total[-1] == 8
    hide = _function("cache")

    def rooms(tag: str) -> set[str]:
        return set(re.findall(rf'"{tag}","mj_hn_neuf"\]}}\n.* mj_hn_piece (\d+)', hide))

    assert len(rooms("mj_hn_lieu_aile")) == 3 >= max(wing)
    # rooms before the wing: one talisman at most in each
    assert len(rooms("mj_hn_lieu") - {"0"}) >= max(a - b for a, b in zip(total, wing, strict=True))


def test_the_building_is_the_same_at_every_game() -> None:
    """Doors, lights, sealed passages and the light of the lamps: all of it is put back."""
    for moment in ("pret", "depart", "fin"):
        assert "function minijeux:hanako/ferme" in _function(moment), moment
    closed = _function("ferme")
    sealed = re.findall(r"^fill ([-\d ]+) stripped_mangrove_wood$", closed, re.M)
    opened = re.findall(
        r"^fill ([-\d ]+) air$", _function("ouvre_aile") + _function("porte_ouverte"), re.M
    )
    assert sorted(sealed) == sorted(opened)
    assert len(sealed) == 3
    assert closed.count("air replace light") == 37


def test_the_places_go_to_those_who_got_out() -> None:
    assert "scoreboard players set @s mj_place 1" in _function("sauve")
    assert "tag @s add mj_hn_classe" in _function("sauve")
    end = _data_pack()["function/soiree/fin_hanako.mcfunction"]
    assert "tag=mj_hn_classe" in end
    # nobody out: nobody has a place
    assert "mj_hn_classe" not in _function("perdus") + _function("tous_pris")


def test_an_empty_school_is_put_away() -> None:
    """Everybody left in the middle of a game: the ghost and her dolls go too."""
    assert "function minijeux:hanako/pret" in _data_pack()["function/phase/hanako_0.mcfunction"]
    assert "execute as @e[tag=mj_hn_ent] at @s run function minijeux:efface" in _function("pret")


def test_the_school_is_dark_whatever_the_screen() -> None:
    sky = json.loads(_data_pack()["worldgen/biome/ecole.json"])["attributes"]
    assert sky["minecraft:visual/fog_end_distance"] <= 24
    assert sky["minecraft:visual/sky_light_factor"] <= 0.12


def test_what_the_game_shows_is_in_the_pack() -> None:
    files = set(zipfile.ZipFile(BytesIO(_players_pack())).namelist())
    text = "".join(v for k, v in _data_pack().items() if k.startswith("function/hanako/"))
    for path in set(re.findall(r'item_model(?:"|=|:)+"minijeux:([\w/]+)"', text)):
        assert f"assets/minijeux/items/{path}.json" in files, path
    for path in set(re.findall(r'camera_overlay:"minijeux:([\w/]+)"', text)):
        assert f"assets/minijeux/textures/{path}.png" in files, path
    for path in set(re.findall(r'texture:"minijeux:([\w/]+)"', text)):
        assert f"assets/minijeux/textures/{path}.png" in files, path


def test_one_player_is_enough() -> None:
    arena = _settings("ArenaSpleef/arenas/hanako.yml")
    assert arena["team-options"]["team-amount"] == "1-8"
    assert "damage-players{option=never}" in arena["options"]
