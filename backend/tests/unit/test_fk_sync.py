"""What is changed in game reaches the app before the plugin's 5-minute save."""

from typing import Any

import pytest

from minecontrol.services.errors import ConflictError
from minecontrol.services.fk_chests import LockedChest
from minecontrol.services.lifecycle import ServerStatus
from support.fallen_kingdom import Game
from support.fallen_kingdom import game as game  # fixture
from support.fk_chests import FIRST, _chest_server

P = "[22:52:41] [Server thread/INFO]: "
CREATED = P + "[Fk] Un nouveau coffre à crocheter a été créé : Tour à la position x:21 y:138 z:-3"
DETAILS = "Il sera crochetable à partir du jour 2. La durée de crochetage est de 30 secondes."


def _rules(game: Game, sid: str) -> dict[str, Any]:
    return dict(game.service.view(sid).rules)


def test_a_rule_typed_in_game_is_kept_by_the_app(game: Game) -> None:
    sid = game.server()
    game.run(sid)
    game.service.set_rules(sid, {"pvpCap": 3})
    game.tracker.line(sid, P + "Lenular91 issued server command: /fk rules pvpCap 1")
    game.tracker.line(sid, P + "[Fk] Le PvP est maintenant actif dès le jour 1 !")
    game.tracker.line(sid, P + "Lenular91 issued server command: /fk rules friendlyFire true")
    game.tracker.line(sid, P + "[Fk] Le PvP entre les membres d'une même équipe est activé !")
    assert _rules(game, sid)["pvpCap"] == 1
    assert _rules(game, sid)["friendlyFire"] is True


@pytest.mark.parametrize(
    "answer",
    [
        P + "Cette règle est déjà définie !",  # refused: no plugin prefix
        P + "<Bob> [Fk] Le PvP est maintenant actif dès le jour 1 !",  # chat
    ],
)
def test_a_refused_or_faked_rule_is_ignored(game: Game, answer: str) -> None:
    sid = game.server()
    game.run(sid)
    game.service.set_rules(sid, {"pvpCap": 3})
    game.tracker.line(sid, P + "Lenular91 issued server command: /fk rules pvpCap 1")
    game.tracker.line(sid, answer)
    game.tracker.line(sid, P + "[Fk] Un jour dure maintenant 20 minutes.")
    assert _rules(game, sid)["pvpCap"] == 3


@pytest.mark.parametrize(
    ("typed", "unrelated"),
    [
        ("pvpCap 1", "[Fk] La partie est maintenant en pause."),
        ("pvpCap 1", "[Fk] Un jour dure maintenant 20 minutes."),
        ("friendlyFire true", "[Fk] La partie reprend."),
        ("deathLimit 0", "[Fk] La partie est maintenant en pause."),
    ],
)
def test_an_unrelated_plugin_line_does_not_confirm_a_rule(
    game: Game, typed: str, unrelated: str
) -> None:
    sid = game.server()
    game.run(sid)
    game.service.set_rules(sid, {"pvpCap": 3, "friendlyFire": False, "deathLimit": 4})
    game.tracker.line(sid, P + f"Lenular91 issued server command: /fk rules {typed}")
    game.tracker.line(sid, P + unrelated)
    rules = _rules(game, sid)
    assert (rules["pvpCap"], rules["friendlyFire"], rules["deathLimit"]) == (3, False, 4)


def test_a_disabled_limit_typed_in_game_is_kept(game: Game) -> None:
    sid = game.server()
    game.run(sid)
    game.service.set_rules(sid, {"deathLimit": 4})
    game.tracker.line(sid, P + "Lenular91 issued server command: /fk rules deathLimit 0")
    game.tracker.line(sid, P + "[Fk] La deathLimit est maintenant désactivée !")
    assert _rules(game, sid)["deathLimit"] == 0


@pytest.mark.parametrize(
    "typed", ["/fk rules pvpCap 0", "/fk rules unknownRule 2", "/fk rules pvpCap deux"]
)
def test_invalid_rules_typed_in_game_are_ignored(game: Game, typed: str) -> None:
    sid = game.server()
    game.run(sid)
    game.service.set_rules(sid, {"pvpCap": 3})
    game.tracker.line(sid, P + f"Lenular91 issued server command: {typed}")
    game.tracker.line(sid, P + "[Fk] Ok.")
    assert _rules(game, sid)["pvpCap"] == 3


def test_a_chest_created_in_game_is_listed_before_the_plugin_saves(game: Game) -> None:
    sid = _chest_server(game)
    game.tracker.line(sid, CREATED)
    game.tracker.line(sid, DETAILS)
    tower = LockedChest("21-138--3", 21, 138, -3, 2, 30, "Tour", "LOCKED")
    assert game.service.chests(sid) == [FIRST, tower]


def test_a_chest_created_then_removed_is_not_listed(game: Game) -> None:
    sid = _chest_server(game)
    game.tracker.line(sid, CREATED)
    game.tracker.line(sid, DETAILS)
    game.tracker.line(sid, P + "[Fk] Le coffre à crocheter Tour a été supprimé.")
    assert game.service.chests(sid) == [FIRST]


def test_a_chest_removed_then_made_again_elsewhere_is_listed_once(game: Game) -> None:
    sid = _chest_server(game)
    game.tracker.line(sid, P + "[Fk] Le coffre à crocheter CoffreJour2 a été supprimé.")
    game.tracker.line(
        sid,
        P + "[Fk] Un nouveau coffre à crocheter a été créé : CoffreJour2 à la position"
        " x:21 y:138 z:-3",
    )
    game.tracker.line(sid, DETAILS)
    moved = LockedChest("21-138--3", 21, 138, -3, 2, 30, "CoffreJour2", "LOCKED")
    assert game.service.chests(sid) == [moved]


def test_the_map_read_never_saves_the_world(game: Game, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = game.server()
    game.run(sid)
    monkeypatch.setattr(game.service.atlas, "scan", lambda *_args: object())
    game.service.terrain(sid)
    assert game.sent == []


def test_the_world_is_saved_only_on_request(game: Game) -> None:
    sid = game.server()
    game.run(sid)
    game.reply = lambda c: P + "Saved the game" if c == "save-all flush" else None
    game.service.save_world(sid)
    assert game.sent == ["save-all flush"]


def test_an_unconfirmed_or_impossible_save_is_reported(game: Game) -> None:
    sid = game.server()
    game.run(sid)
    game.service.save_timeout = 0.05
    with pytest.raises(ConflictError) as silent:
        game.service.save_world(sid)
    assert silent.value.code == "save_not_confirmed"
    game.statuses[sid] = ServerStatus.STOPPED
    with pytest.raises(ConflictError) as stopped:
        game.service.save_world(sid)
    assert stopped.value.code == "server_not_running"
