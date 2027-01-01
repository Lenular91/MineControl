"""Every plugin rule read from FallenKingdom's save.yml."""

from pathlib import Path

from minecontrol.schemas.fallen_kingdom import FkView
from minecontrol.services.fk_commands import rule_command
from minecontrol.services.fk_console import load_rules, read_rules
from support.fallen_kingdom import Game
from support.fallen_kingdom import game as game  # fixture

SAVE = """last_version: 2.24.10
FkPI:
  RulesManager:
    Rules:
      AutoPause:
        after-day: false
        after-capture: true
      AllowedBlocks:
        value:
        - TORCH
        - OAK_SIGN
      RespawnAtHome:
        value: true
      TntCap:
        value: 6
      DayDuration:
        value: 24000
      DisabledPotions:
        '0':
          Type: STRONG_POISON
          Extended: false
          Upgraded: true
        '1':
          Type: STRONG_HEALING
          Extended: false
          Upgraded: true
      VerticalLimit:
        value: 40
      GlobalChatPrefix:
        value: '!'
      ChestLimit:
        value: 20
      EndCap:
        value: 1
      PvpCap:
        value: 3
      ChargedCreepers:
        value: 10050001
      PlaceBlockInCave:
        value: false
        MinimumBlocs: 3
      FriendlyFire:
        value: true
  ChestsRoomsManager:
    CaptureTime: 60
    CoreHealth: 500
    RegenerationPerMinute: 20
    RegenerationPerMinutePerAlly: 10
    Offset: 2
    Enabled: true
Game:
  State: BEFORE_STARTING
"""


def test_rules_read_from_the_save() -> None:
    rules = read_rules(SAVE)
    assert rules["dayDuration"] == 20
    assert (rules["creeperSpawn"], rules["creeperDrop"], rules["creeperTnt"]) == (10, 50, 1)
    assert rules["endCap"] == 1
    assert rules["pvpCap"] == 3
    assert rules["tntCap"] == 6
    assert rules["pauseAfterDay"] is False
    assert rules["pauseAfterCapture"] is True
    assert rules["placeBlockInCave"] is False
    assert rules["friendlyFire"] is True
    assert rules["verticalLimit"] == 40
    assert rules["globalChatPrefix"] == "!"
    assert rules["allowedBlocks"] == ["TORCH", "OAK_SIGN"]
    assert rules["disabledPotions"] == ["STRONG_POISON", "STRONG_HEALING"]
    assert rules["chestsRoom"] == {
        "captureTime": 60,
        "coreHealth": 500,
        "regeneration": 20,
        "regenerationPerAlly": 10,
        "offset": 2,
        "enabled": True,
    }
    assert "netherCap" not in rules  # absent from the save: unknown, not guessed


def test_wrong_types_are_left_out() -> None:
    text = SAVE.replace("value: 6", "value: 'six'").replace("value: true\n  ", "value: 3\n  ")
    rules = read_rules(text.replace("- TORCH", "- '../x'"))
    assert "tntCap" not in rules
    assert rules["allowedBlocks"] == ["OAK_SIGN"]


def test_broken_or_missing_saves() -> None:
    assert read_rules("FkPI: [") == {}
    assert read_rules("just text") == {}
    assert read_rules("") == {}


def test_load_rules(tmp_path: Path) -> None:
    assert load_rules(tmp_path) is None
    save = tmp_path / "plugins" / "FallenKingdom" / "save.yml"
    save.parent.mkdir(parents=True)
    save.write_text(SAVE, encoding="utf-8")
    loaded = load_rules(tmp_path)
    assert loaded is not None and loaded["endCap"] == 1


def test_view_shows_the_plugin_rules(game: Game) -> None:
    sid = game.server()
    assert game.service.view(sid).plugin_rules is None
    save = game.servers_dir / sid / "plugins" / "FallenKingdom" / "save.yml"
    save.parent.mkdir(parents=True)
    save.write_text(SAVE, encoding="utf-8")
    rules = game.service.view(sid).plugin_rules
    assert rules is not None and rules["dayDuration"] == 20
    assert FkView.build(game.service.view(sid)).plugin_rules == rules


def test_vertical_limit_is_a_rule() -> None:
    assert rule_command("verticalLimit", 40) == "fk rules verticalLimit 40"
