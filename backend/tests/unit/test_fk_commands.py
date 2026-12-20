"""Fallen Kingdom commands and rules: only checked names and values reach the console."""

import json

import pytest

from minecontrol.services.errors import RuleViolationError
from minecontrol.services.fk_commands import (
    COLORS,
    DEFAULT_TEAMS,
    PRESETS,
    RULES,
    add_player,
    base_link,
    border,
    force_old_combat,
    game,
    lang_fr,
    ocm_reload,
    op,
    rule_command,
    set_base_typed,
    spread,
    team_color,
    team_create,
    team_remove,
    valid_player,
    valid_team,
    whitelist_add,
)


@pytest.mark.parametrize("bad", ["", "a b", "x;op me", "Rouge/", "é", "a" * 17, "R\nstop"])
def test_bad_team_names_are_refused(bad: str) -> None:
    with pytest.raises(RuleViolationError):
        valid_team(bad)


@pytest.mark.parametrize("bad", ["ab", "a b", "Lenular91;", "x" * 17, "é" * 4, "a\nb"])
def test_bad_player_names_are_refused(bad: str) -> None:
    with pytest.raises(RuleViolationError):
        valid_player(bad)


def test_good_names_pass() -> None:
    assert valid_team("Rouge_2") == "Rouge_2"
    assert valid_player("Lenular91") == "Lenular91"


def test_rule_command_checks_names_and_bounds() -> None:
    assert rule_command("pvpCap", 2) == "fk rules pvpCap 2"
    assert rule_command("deepPause", False) == "fk rules deepPause false"
    for name, value in [("dayDuration", 0), ("pvpCap", 100), ("unknownRule", 1), ("deepPause", 3)]:
        with pytest.raises(RuleViolationError):
            rule_command(name, value)


def test_presets_use_known_rules_only() -> None:
    assert PRESETS["classique"] == {
        "pvpCap": 2,
        "netherCap": 3,
        "tntCap": 4,
        "endCap": 5,
        "dayDuration": 20,
    }
    assert PRESETS["rapide"] == {
        "pvpCap": 1,
        "netherCap": 2,
        "tntCap": 2,
        "endCap": 3,
        "dayDuration": 10,
    }
    assert all(name in RULES for preset in PRESETS.values() for name in preset)


def test_team_and_game_commands() -> None:
    assert team_create("Rouge") == "fk team create Rouge"
    assert team_remove("Rouge") == "fk team remove Rouge"
    assert team_color("Rouge", "rouge") == "fk team setColor Rouge rouge"
    assert add_player("Lenular91", "Rouge") == "fk team addPlayer Lenular91 Rouge"
    assert op("Lenular91") == "op Lenular91"
    assert whitelist_add("Lenular91") == "whitelist add Lenular91"
    assert game("pause") == "fk game pause"
    assert lang_fr() == "fk lang set fr"
    assert ocm_reload() == "ocm reload"
    with pytest.raises(RuleViolationError):
        team_color("Rouge", "red;op")


def test_default_teams_use_plugin_colors() -> None:
    assert [name for name, _ in DEFAULT_TEAMS] == [
        "Rouge",
        "Bleu",
        "Vert",
        "Jaune",
        "Violet",
        "Orange",
        "Cyan",
        "Rose",
        "Aqua",
        "Blanc",
    ]
    assert all(color in COLORS for _, color in DEFAULT_TEAMS)


def test_base_commands() -> None:
    # 1.19.4 and later: straight onto the surface, water included (spreadplayers refuses water).
    # The chunk is loaded first: an unloaded one is refused (seen on 26.3).
    surface = [
        "forceload add 300 -12",
        "execute positioned 300 0 -12 positioned over motion_blocking run tp Lenular91 ~ ~ ~",
        "forceload remove 300 -12",
    ]
    assert spread("Lenular91", 300, -12, "26.3") == surface
    assert spread("Lenular91", 300, -12, "1.19.4") == surface
    assert spread("Lenular91", 300, -12, "1.19.3") == ["spreadplayers 300 -12 0 1 false Lenular91"]
    assert spread("Lenular91", 300, -12, "1.8.8") == ["spreadplayers 300 -12 0 1 false Lenular91"]
    assert spread("Lenular91", 300, -12, "26.4-rc-1")[0] == "forceload add 300 -12"
    assert set_base_typed("Rouge", 15, None) == "/fk team setBase Rouge 15"
    assert set_base_typed("Rouge", 15, "stone_bricks") == "/fk team setBase Rouge 15 stone_bricks"
    assert border(1300) == ["worldborder center 0 0", "worldborder set 1300"]
    with pytest.raises(RuleViolationError):
        set_base_typed("Rouge", 3, None)
    with pytest.raises(RuleViolationError):
        set_base_typed("Rouge", 15, "stone bricks")


def test_base_link_is_one_line_with_both_click_forms() -> None:
    link = base_link("Lenular91", "Rouge", 15, None)
    assert link.startswith("tellraw Lenular91 ") and "\n" not in link
    payload = json.loads(link.removeprefix("tellraw Lenular91 "))
    assert payload[-1]["click_event"] == {
        "action": "run_command",
        "command": "/fk team setBase Rouge 15",
    }
    assert payload[-1]["clickEvent"] == {
        "action": "run_command",
        "value": "/fk team setBase Rouge 15",
    }
    assert "Rouge" in payload[-1]["text"]


def test_force_old_combat() -> None:
    config = 'worlds:\n  # comment\n  __default__: [ "old", "new" ]\nother: 1\n'
    assert force_old_combat(config) == 'worlds:\n  # comment\n  __default__: [ "old" ]\nother: 1\n'
    assert force_old_combat('worlds:\n  __default__: [ "old" ]\n') is None
    assert force_old_combat("nothing: here\n") is None
