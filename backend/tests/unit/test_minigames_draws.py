"""Two players do the last thing of a game in the same tick: the order of the players in the
world never decides who wins. Each case was seen in a real game, played by the robots."""

import re

import pytest

from support.minigames_duels import BEDS, DUELS, HALLS, Draw, _constants
from support.minigames_pack import _data_pack

POINTS = [hall for hall in HALLS if hall.split("_s")[0] in ("tours", "towers", "hikabrain")]
IN_BEDS = [hall for hall in HALLS if hall.split("_s")[0] in BEDS]
RACES = ["jump", "dropper", "bateaux", "elytres"]
SHOWN = ("title ", "tellraw ", "playsound ", "particle ", "effect ", "schedule ", "clear ")


class Table(Draw):
    """Runs what decides of the end of a game: its scores, and the functions it calls."""

    def __init__(self, game: str, inside: str, **scores: int) -> None:
        self.duel, self.inside = game, re.compile(inside)
        self.teams = []
        self.pack = _data_pack()
        self.scores = _constants() | {f"#{game}_{name}": value for name, value in scores.items()}
        self.called: list[str] = []

    def command(self, line: str, me: int | None) -> bool:
        if line.startswith((*SHOWN, "tag ", "return ", "#")):
            return line.startswith("return ")
        if called := re.fullmatch(rf"function minijeux:{self.duel}/(\w+)", line):
            if self.inside.fullmatch(called[1]):
                self.run(called[1], me)
            else:
                self.called.append(called[1])
            return False
        if re.match(r"scoreboard players \w+ (@s|@a\S*) ", line):
            return False  # their own scores
        return super().command(line, me)

    def execute(self, line: str, me: int | None) -> bool:
        if re.match(r"as @a|store result score \S+ mj_n if entity|if entity", line):
            return False
        return super().execute(line, me)


def _goal(hall: str) -> int:
    found = re.search(
        r"pts_1 mj_n matches (\d+)\.\.", _data_pack()[f"function/{hall}/point_1.mcfunction"]
    )
    assert found
    return int(found[1])


@pytest.mark.parametrize("hall", POINTS)
@pytest.mark.parametrize("order", [(1, 2), (2, 1)])
def test_two_last_points_at_once_are_a_tie(hall: str, order: tuple[int, int]) -> None:
    last = _goal(hall) - 1
    table = Table(hall, r"point_\d|juge", p=2, pts_1=last, pts_2=last)
    for team in order:
        table.run(f"point_{team}")
    assert table.scores[f"#{hall}_juge"] == 1
    table.run("juge")
    assert table.called == ["marque"]  # nobody wins yet: the next point does
    table.run(f"point_{order[1]}")
    table.run("juge")
    assert table.called == ["marque", f"gagne_{order[1]}"]


@pytest.mark.parametrize("hall", POINTS)
@pytest.mark.parametrize("team", [1, 2])
def test_the_last_point_still_wins(hall: str, team: int) -> None:
    last = _goal(hall) - 1
    table = Table(hall, r"point_\d|juge", p=2, **{f"pts_{team}": last, f"pts_{3 - team}": last - 1})
    table.run(f"point_{3 - team}")  # the others score as well, one too few
    table.run(f"point_{team}")
    table.run("juge")
    assert table.called == ["marque", f"gagne_{team}"]


@pytest.mark.parametrize("hall", [hall for hall in POINTS if hall.startswith("hikabrain")])
def test_hikabrain_looks_at_both_beds_before_anybody_goes_home(hall: str) -> None:
    lines = _data_pack()[f"function/{hall}/jeu.mcfunction"].splitlines()
    touch = [k for k, line in enumerate(lines) if "tag @s add mj_but" in line]
    points = [k for k, line in enumerate(lines) if line.endswith("/buts")]
    assert len(touch) == 2 and len(points) == 1
    assert max(touch) < points[0]
    assert not any("return run" in lines[k] for k in (*touch, *points))
    goals = _data_pack()[f"function/{hall}/buts.mcfunction"]
    assert "/point_1" in goals and "/point_2" in goals


@pytest.mark.parametrize("hall", [hall for hall in HALLS if hall.split("_s")[0] in DUELS])
def test_the_end_of_a_duel_is_judged_after_everybody_played(hall: str) -> None:
    lines = _data_pack()[f"function/{hall}/partie.mcfunction"].splitlines()
    judge = f"execute if score #{hall}_juge mj_n matches 1.. run function minijeux:{hall}/juge"
    assert lines.index(judge) > lines.index(f"function minijeux:{hall}/jeu")
    assert (
        f"scoreboard players set #{hall}_juge mj_n 0"
        in (_data_pack()[f"function/{hall}/remise.mcfunction"])
    )


@pytest.mark.parametrize("hall", IN_BEDS)
def test_the_last_two_out_at_once_are_a_tie(hall: str) -> None:
    out = _data_pack()[f"function/{hall}/elimine.mcfunction"]
    assert "/equipes_restent" not in out  # the other one may be next in the same tick
    assert f"scoreboard players set #{hall}_juge mj_n 1" in out
    table = Table(hall, r"juge|equipes_restent|vide_\d", p=2, total=2, en_1=1, en_2=1)
    table.run("juge")
    assert table.called == ["sort_1", "sort_2", "egalite"]
    assert table.scores["#a"] == 2  # the place of both: nobody is the first


@pytest.mark.parametrize("game", RACES)
def test_the_same_time_is_the_same_place(game: str) -> None:
    lines = _data_pack()[f"function/{game}/arrivee.mcfunction"].splitlines()
    race = Table(game, r"nothing", a=0)
    places = []
    for ticks in (100, 100, 100, 130):
        for line in lines:
            if line.startswith(("scoreboard players", "execute if score", "execute unless score")):
                if "@s" in line or "mj_n" not in line or "/record" in line:
                    continue
                race.command(line, None)
            elif line.endswith("/temps"):
                race.scores["#u"] = ticks
        places.append(race.scores[f"#{game}_ex"])
    assert places == [1, 1, 1, 4]
    assert f"scoreboard players operation @s mj_place = #{game}_ex mj_n" in lines
    # the first of the next race never takes the place of the last of this one
    race.scores[f"#{game}_a"] = 0
    for line in lines:
        mine = "@s" in line or "/record" in line or "mj_n" not in line
        if line.startswith(("scoreboard players", "execute")) and not mine:
            race.command(line, None)
    assert race.scores[f"#{game}_ex"] == 1


def test_a_murder_without_anybody_left_ends() -> None:
    judge = _data_pack()["function/murder/juge.mcfunction"].splitlines()
    nobody = [
        line for line in judge if "#tueurs mj_n matches 0 if score #bons mj_n matches 0" in line
    ]
    assert nobody and nobody[-1].endswith("return run function minijeux:murder/personne")
    end = _data_pack()["function/murder/personne.mcfunction"]
    assert "function minijeux:murder/fin" in end
    assert "mj_place 1" in end  # the last ones to die are not the first


def test_a_pictionary_without_a_word_found_has_no_winner() -> None:
    podium = _data_pack()["function/pictionary/podium.mcfunction"].splitlines()
    none = next(k for k, line in enumerate(podium) if line.endswith("/sans"))
    assert "return run" in podium[none]
    assert none < next(k for k, line in enumerate(podium) if "mj_pi_classe" in line)
    alone = _data_pack()["function/pictionary/sans.mcfunction"]
    assert "function minijeux:pictionary/fin" in alone
    assert "mj_pi_classe" not in alone


@pytest.mark.parametrize("game", ["spleef", "tnt_run", "jump", "bedwars"])
def test_an_arena_is_open_only_once_its_end_is_over(game: str) -> None:
    opens = [
        line
        for text in _data_pack().values()
        for line in text.splitlines()
        if line.endswith(f"function minijeux:phase/{game}_0") and f"#{game} mj_n" in line
    ]
    assert opens
    assert all(f"unless score #{game}_p mj_n matches 3" in line for line in opens)


def test_after_a_crash_nobody_is_in_an_arena_any_more() -> None:
    """Only the arena takes a player's place back, when they leave: a server that dies does not."""
    pack = _data_pack()
    start = pack["function/charge.mcfunction"].splitlines()
    # never while somebody plays: « /reload » loads the pack too
    forget = "execute unless entity @a run scoreboard players reset * mj_lieu"
    assert start.index("scoreboard objectives add mj_lieu dummy") < start.index(forget)
    back = pack["function/sort.mcfunction"].splitlines()
    assert "execute unless score @s mj_lieu matches 0.. run function minijeux:arene/panne" in back
    tidy = pack["function/arene/panne.mcfunction"].splitlines()
    assert "scoreboard players set @s mj_lieu 0" in tidy
    assert "attribute @s attack_damage base set 1" in tidy  # the plugin of the arenas gives two
    halls = {name.split("/")[-1][4:-11] for name in pack if name.startswith("function/soiree/fin_")}
    assert halls
    assert {f"tag @s remove mj_vivant_{hall}" for hall in halls} <= set(tidy)


def test_what_is_planned_is_cancelled_in_the_same_world() -> None:
    """A plan made from the world of the arenas is not found by who cancels it from the lobby:
    « back to the lobby in 8 seconds » then sent away the players of the next game."""
    plans = [
        line
        for text in _data_pack().values()
        for line in text.splitlines()
        if re.search(r"\bschedule (function|clear) ", line)
    ]
    cancelled = {m[1] for line in plans if (m := re.search(r"schedule clear (\S+)", line))}
    assert "minijeux:hanako/sortie" in cancelled
    for line in plans:
        name = re.search(r"schedule (?:function|clear) (\S+)", line)
        assert name
        if name[1] in cancelled or name[1].endswith("/sortie"):
            assert "execute in minecraft:overworld run schedule " in line, line
