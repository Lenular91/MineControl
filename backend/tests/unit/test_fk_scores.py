"""Fallen Kingdom: kills and deaths, from the plugin's save and its console lines (ADR 0068).

The save, the deaths and the final counters below come from real games played by
bots on Minecraft 1.8.8 and 26.1.2 with the plugin 2.24.10.
"""

from datetime import UTC, datetime, timedelta

import pytest

from minecontrol.services import fk_commands as fk
from minecontrol.services.fk_console import FkFall
from minecontrol.services.fk_scores import (
    PlayerScore,
    Scores,
    TeamScore,
    after,
    announcement,
    read_scores,
    standing,
    unsaved,
)

T0 = datetime(2026, 12, 26, 16, 49, tzinfo=UTC)

SAVE = """\
last_version: 2.24.10
FkPI:
  TeamManager:
    Rouge:
      Members:
      - Aka1
      - Aka2
      Color: '#ff5555'
      Base:
        Center: {{World: plat, X: 60, Y: 4, Z: 60}}
        Material: AIR
        Radius: 5
        Nexus:
          type: chests-room
          state: NORMAL
    Bleu:
      Members:
      - Ao1
      - Ao2
      Color: '#5555ff'
      Base:
        Center: {{World: plat, X: -60, Y: 4, Z: 60}}
        Material: AIR
        Radius: 5
        Nexus:
          type: chests-room
          state: {blue}
    Jaune:
      Members:
      - Ki1
      Color: '#ffff55'
    Vide:
      Members: []
      Color: '#aaaaaa'
    nametag-integration:
      use-main-scoreboard: true
Game:
  State: {state}
  Day: {day}
  Time: 5411
PlayerManager:
  Players:
    Aka1: {{Kills: {kills}, Deaths: 0, KnowsSbEdit: false}}
    Ao1: {{Kills: 0, Deaths: 0, KnowsSbEdit: false}}
    Nemo: {{Kills: 0, Deaths: 0, KnowsSbEdit: false}}
"""


def text(state: str = "STARTED", *, blue: str = "NORMAL", kills: str = "0", day: str = "3") -> str:
    return SAVE.format(state=state, blue=blue, kills=kills, day=day)


def read(**changes: str) -> Scores:
    scores = read_scores(text(**changes), T0)
    assert scores is not None
    return scores


def fall(victim: str, killer: str | None, seconds: int = 1) -> FkFall:
    return FkFall(victim, killer, T0 + timedelta(seconds=seconds))


def counters(scores: Scores) -> dict[str, tuple[int, int]]:
    return {p.name: (p.kills, p.deaths) for team in scores.teams for p in team.players}


def test_the_save_of_a_running_game() -> None:
    scores = read(kills="4")
    assert (scores.saved_at, scores.day) == (T0, 3)
    assert scores.teams == (
        TeamScore("Rouge", "#ff5555", False, (PlayerScore("Aka1", 4, 0), PlayerScore("Aka2"))),
        TeamScore("Bleu", "#5555ff", False, (PlayerScore("Ao1"), PlayerScore("Ao2"))),
        TeamScore("Jaune", "#ffff55", False, (PlayerScore("Ki1"),)),
    )  # a team without anybody does not play


@pytest.mark.parametrize("state", ["BEFORE_STARTING", "STARTING", "AUTRE"])
def test_no_scores_without_a_running_game(state: str) -> None:
    assert read_scores(text(state), T0) is None


def test_a_paused_game_has_scores() -> None:
    assert read_scores(text("PAUSE"), T0) is not None


@pytest.mark.parametrize(
    "broken",
    [
        "Game: [oops",
        "[]",
        "Game:\n  State: STARTED\n",
        "Game:\n  State: STARTED\nFkPI:\n  TeamManager: 3\n",
        "Game: {State: STARTED}\nFkPI: {TeamManager: {Rouge: x, Bleu: {Members: 3}}}\n",
        "&a [*a, *a]",
    ],
)
def test_a_save_without_readable_teams_has_no_scores(broken: str) -> None:
    assert read_scores(broken, T0) is None


def test_unexpected_values_are_left_out() -> None:
    odd = text(kills="-3", day="many").replace("'#ff5555'", "'red; x'").replace("- Aka2", "- [1]")
    scores = read_scores(odd, T0)
    assert scores is not None
    assert scores.day is None
    assert scores.teams[0] == TeamScore("Rouge", None, False, (PlayerScore("Aka1", 0, 0),))


def test_the_deaths_since_the_save_follow_the_plugins_rules() -> None:
    """The very sequence of the trial games, and the counters the plugin saved after it."""
    played = [
        fall("Ao1", "Aka1"),
        fall("Aka2", "Ao1"),
        fall("Ki1", None),
        fall("Ao2", None),
        fall("Nemo", "Aka1"),  # nobody's player: a kill, but no death to count
        fall("Aka1", "Nemo"),  # killed by a player without a team: nothing counts
        fall("Aka2", "Aka1"),  # a teammate counts like anyone
    ]
    assert counters(after(read(), played)) == {
        "Aka1": (3, 0),
        "Aka2": (0, 2),
        "Ao1": (1, 1),
        "Ao2": (0, 1),
        "Ki1": (0, 1),
    }


def test_the_deaths_before_the_save_are_already_counted() -> None:
    scores = after(read(kills="4"), [fall("Ao1", "Aka1", -20), fall("Ao1", "aka1", 20)])
    assert counters(scores)["Aka1"] == (5, 0)
    assert counters(scores)["Ao1"] == (0, 1)


def test_a_mob_is_not_a_player_without_a_team() -> None:
    scores = after(read(), [fall("Aka1", "Zombie"), fall("Aka1", "Aka1")])
    # Killed by one's own arrow: the plugin sees no killer.
    assert counters(scores)["Aka1"] == (0, 2)


LAUNCHED = [("Rouge", "rouge", ("Aka1", "Aka2")), ("Bleu", "bleu", ("Ao1",)), ("Vide", "gris", ())]


def test_a_game_the_plugin_did_not_save() -> None:
    """Its teams are the ones sent before the launch, its counters start from nothing."""
    assert unsaved(T0, LAUNCHED, ["Aka1", "Nemo"], []) is None  # nothing to tell yet
    played = [
        fall("Ao1", "Aka1", -5),  # before the launch
        fall("Ao1", "aka1"),
        fall("Aka2", None),
        fall("Aka2", "Nemo"),  # the game master, without a team: nothing counts
        fall("Nemo", "Ao1"),
    ]
    scores = unsaved(T0, LAUNCHED, ["Aka1", "nemo"], played)
    assert scores is not None
    assert (scores.saved, scores.saved_at, scores.day) == (False, T0, None)
    assert scores.teams == (
        TeamScore("Rouge", "#ff5555", None, (PlayerScore("Aka1", 1, 0), PlayerScore("Aka2", 0, 1))),
        TeamScore("Bleu", "#5555ff", None, (PlayerScore("Ao1", 1, 1),)),
    )  # which rooms were captured stays unknown
    assert standing(scores.teams) is None
    assert unsaved(T0, LAUNCHED, [], played[:1]) is None
    assert unsaved(T0, [("Rouge", "rouge", ())], [], played) is None


def test_every_colour_of_the_application_has_its_colour_in_game() -> None:
    assert set(fk.COLOR_CODES) == fk.COLORS
    # The save of the trial games: the same teams, their colours written by the plugin.
    assert [team.color for team in read().teams] == [
        fk.COLOR_CODES["rouge"],
        fk.COLOR_CODES["bleu"],
        fk.COLOR_CODES["jaune"],
    ]


def test_the_last_team_whose_room_was_not_captured() -> None:
    red = TeamScore("Rouge", None, False, ())
    blue = TeamScore("Bleu", None, True, ())
    yellow = TeamScore("Jaune", None, False, ())
    assert standing([red, blue]) == "Rouge"
    assert standing([red, blue, yellow]) is None
    assert standing([red]) is None
    assert standing([blue, blue]) is None
    unknown = TeamScore("Vert", None, None, ())
    assert standing([red, unknown]) is None
    assert standing([blue, unknown]) is None  # the plugin did not save this game
    assert read(blue="CAPTURED").teams[1].captured is True
    assert read(blue="CAPTURING").teams[1].captured is False


def team(name: str, *players: tuple[str, int, int]) -> TeamScore:
    return TeamScore(name, None, False, tuple(PlayerScore(*p) for p in players))


def test_the_announcement() -> None:
    teams = [team("Rouge", ("Aka1", 5, 1), ("Aka2", 2, 2)), team("Bleu", ("Ao1", 3, 4))]
    assert announcement(teams, "Rouge") == [
        "Partie terminée : victoire de l'équipe Rouge !",
        "Meilleur tueur : Aka1 (5 kills).",
        "Kills par équipe : Rouge 7, Bleu 3.",
    ]


def test_the_announcement_of_a_quiet_or_tied_game() -> None:
    quiet = [team("Rouge", ("Aka1", 0, 1)), team("Bleu", ("Ao1", 0, 0))]
    assert announcement(quiet, None) == ["Partie terminée !"]
    tied = [team("Rouge", ("Aka1", 1, 0), ("Aka2", 1, 0)), team("Bleu", ("Ao1", 1, 3))]
    assert announcement(tied, None)[1] == "Meilleurs tueurs : Aka1, Aka2 et Ao1 (1 kill)."
    crowd = [team("Rouge", *[(f"P{i}", 2, 0) for i in range(5)])]
    assert announcement(crowd, None)[1] == "Meilleurs tueurs : 5 joueurs à égalité (2 kills)."
