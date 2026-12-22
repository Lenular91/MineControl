"""Fallen Kingdom: the commands MineControl sends to a server, and the plugin's
rules (ADR 0042).

Every command is built here from checked parts only: team names, player
names, colours, rule names and values, coordinates, radii and wall blocks.
Nothing typed by the user goes into a command unchecked, so one request can
never carry a second command. The plugin (FallenKingdom by syldium) is driven
through its console commands; its files are never written.
"""

import json
import re
from dataclasses import dataclass
from typing import Literal

from minecontrol.services.errors import RuleViolationError

_TEAM = re.compile(r"[A-Za-z0-9_]{1,16}")
_PLAYER = re.compile(r"[A-Za-z0-9_]{3,16}")
_BLOCK = re.compile(r"[a-z_]{1,40}")
_WALL = re.compile(r"[a-z_]{1,37}(?::(?:1[0-5]|[0-9]))?|[a-z_]{1,40}")
_OCM_DEFAULT = re.compile(r"^(\s+)__default__:.*$", re.MULTILINE)
_OCM_OLD_ONLY = '[ "old" ]'

MIN_BASE_RADIUS = 4  # the plugin refuses smaller bases
MAX_BASE_RADIUS = 200
DEFAULT_BASE_RADIUS = 15

# The plugin's colour names (fkpi/util/Color.java).
COLORS = frozenset(
    {
        "bleu",
        "cyan",
        "aqua",
        "rouge",
        "lime",
        "vert",
        "violet",
        "magenta",
        "rose",
        "orange",
        "jaune",
        "blanc",
        "noir",
        "gris",
    }
)

DEFAULT_TEAMS: list[tuple[str, str]] = [
    ("Rouge", "rouge"),
    ("Bleu", "bleu"),
    ("Vert", "vert"),
    ("Jaune", "jaune"),
    ("Violet", "violet"),
    ("Orange", "orange"),
    ("Cyan", "cyan"),
    ("Rose", "rose"),
    ("Aqua", "aqua"),
    ("Blanc", "blanc"),
]

RuleKind = Literal["day", "minutes", "bool", "int"]
RuleGroup = Literal["calendrier", "assauts", "combat", "divers"]


@dataclass(frozen=True)
class RuleSpec:
    name: str
    kind: RuleKind
    group: RuleGroup
    label: str
    minimum: int | None = None
    maximum: int | None = None


def _day(name: str, label: str) -> RuleSpec:
    return RuleSpec(name, "day", "calendrier", label, 1, 99)


def _flag(name: str, group: RuleGroup, label: str) -> RuleSpec:
    return RuleSpec(name, "bool", group, label)


RULES: dict[str, RuleSpec] = {
    rule.name: rule
    for rule in (
        _day("pvpCap", "Jour du PvP"),
        _day("netherCap", "Jour d'ouverture du Nether"),
        _day("tntCap", "Jour des assauts"),
        _day("endCap", "Jour d'ouverture de l'End"),
        RuleSpec("dayDuration", "minutes", "calendrier", "Durée d'un jour (minutes)", 1, 120),
        _flag("eternalDay", "calendrier", "Jour éternel"),
        _flag("pauseAfterDay", "calendrier", "Pause à chaque fin de journée"),
        _flag("pauseAfterCapture", "assauts", "Pause après une capture"),
        _flag("placeBlockInCave", "divers", "Pose de blocs en grotte"),
        RuleSpec("creeperSpawn", "int", "assauts", "Creepers chargés (%)", 0, 100),
        RuleSpec("creeperDrop", "int", "assauts", "Chance de butin TNT (%)", 0, 100),
        RuleSpec("creeperTnt", "int", "assauts", "TNT par butin", 0, 64),
        _flag("deepPause", "divers", "Pause complète (mobs figés)"),
        _flag("tntJump", "assauts", "TNT jump autorisé"),
        _flag("enderpearlAssault", "assauts", "Assaut à l'ender pearl"),
        _flag("netherAssault", "assauts", "Assaut par le Nether"),
        _flag("bucketAssault", "assauts", "Assaut au seau"),
        _flag("blastProofBase", "assauts", "Bases résistantes aux explosions"),
        RuleSpec("chestLimit", "int", "assauts", "Distance max des coffres (0 : aucune)", 0, 1000),
        RuleSpec("captureRate", "int", "assauts", "Taux de capture (%)", 1, 100),
        _flag("friendlyFire", "combat", "Tir ami"),
        _flag("healthBelowName", "combat", "Vie sous le pseudo"),
        RuleSpec("deathLimit", "int", "combat", "Morts avant élimination (0 : aucune)", 0, 99),
        _flag("respawnAtHome", "divers", "Réapparition à la base"),
        _flag("privateChests", "divers", "Coffres privés"),
        RuleSpec(
            "verticalLimit",
            "int",
            "divers",
            "Hauteur max. au-dessus de la base (0 : aucune)",
            0,
            320,
        ),
    )
}

PRESETS: dict[str, dict[str, int | bool]] = {
    "classique": {"pvpCap": 2, "netherCap": 3, "tntCap": 4, "endCap": 5, "dayDuration": 20},
    "rapide": {"pvpCap": 1, "netherCap": 2, "tntCap": 2, "endCap": 3, "dayDuration": 10},
}

GameAction = Literal["start", "pause", "resume", "stop"]


def valid_team(name: str) -> str:
    if not _TEAM.fullmatch(name):
        raise RuleViolationError(
            "invalid_team_name",
            "A team name has 1 to 16 letters (A-Z), digits or underscores.",
        )
    return name


def valid_player(name: str) -> str:
    if not _PLAYER.fullmatch(name):
        raise RuleViolationError(
            "invalid_player_name",
            "A player name has 3 to 16 letters (A-Z), digits or underscores.",
        )
    return name


def is_player(name: str) -> bool:
    return _PLAYER.fullmatch(name) is not None


def valid_color(color: str) -> str:
    if color not in COLORS:
        raise RuleViolationError("invalid_team_color", f"Unknown team colour: {color[:20]!r}.")
    return color


def valid_rule(name: str, value: int | bool) -> int | bool:
    spec = RULES.get(name)
    if spec is None:
        raise RuleViolationError("invalid_rule", f"Unknown rule: {name[:40]!r}.")
    if spec.kind == "bool":
        if not isinstance(value, bool):
            raise RuleViolationError("invalid_rule_value", f"{name} is true or false.")
        return value
    if isinstance(value, bool) or not isinstance(value, int):
        raise RuleViolationError("invalid_rule_value", f"{name} is a whole number.")
    low = spec.minimum if spec.minimum is not None else value
    high = spec.maximum if spec.maximum is not None else value
    if not low <= value <= high:
        raise RuleViolationError("invalid_rule_value", f"{name} goes from {low} to {high}.")
    return value


def _radius(radius: int) -> int:
    if not MIN_BASE_RADIUS <= radius <= MAX_BASE_RADIUS:
        raise RuleViolationError(
            "invalid_base_radius",
            f"A base radius goes from {MIN_BASE_RADIUS} to {MAX_BASE_RADIUS} blocks.",
        )
    return radius


def _block(block: str | None) -> str | None:
    if block is not None and not _WALL.fullmatch(block):
        raise RuleViolationError("invalid_wall_block", "A wall block is a Minecraft block id.")
    return block


def check_wall(block: str | None, version: str) -> None:
    """« wool:14 »: a variant's number, before Minecraft 1.13 only."""
    if block is not None and ":" in block and _numbers(version) >= (1, 13):
        raise RuleViolationError("invalid_wall_block", "This version names each variant.")


def rule_command(name: str, value: int | bool) -> str:
    checked = valid_rule(name, value)
    text = ("true" if checked else "false") if isinstance(checked, bool) else str(checked)
    if name in CREEPERS:
        raise RuleViolationError("invalid_rule_value", "Set all three creeper values together.")
    command = {
        "pauseAfterDay": "autoPause afterDay",
        "pauseAfterCapture": "autoPause afterCapture",
    }.get(name, name)
    return f"fk rules {command} {text}"


CREEPERS = ("creeperSpawn", "creeperDrop", "creeperTnt")


def rule_commands(
    rules: dict[str, int | bool], changed: dict[str, int | bool] | None = None
) -> list[str]:
    selected = rules if changed is None else changed
    commands = [rule_command(k, v) for k, v in selected.items() if k not in CREEPERS]
    if any(k in selected for k in CREEPERS):
        if not all(k in rules for k in CREEPERS):
            raise RuleViolationError("invalid_rule_value", "Set all three creeper values together.")
        args = " ".join(str(valid_rule(k, rules[k])) for k in CREEPERS)
        commands.append(f"fk rules chargedCreepers {args}")
    return commands


def team_create(team: str) -> str:
    return f"fk team create {valid_team(team)}"


def team_remove(team: str) -> str:
    return f"fk team remove {valid_team(team)}"


def team_color(team: str, color: str) -> str:
    return f"fk team setColor {valid_team(team)} {valid_color(color)}"


def remove_player(player: str) -> str:
    return f"fk team removePlayer {valid_player(player)}"


def add_player(player: str, team: str) -> str:
    return f"fk team addPlayer {valid_player(player)} {valid_team(team)}"


def op(player: str) -> str:
    return f"op {valid_player(player)}"


def whitelist_add(player: str) -> str:
    return f"whitelist add {valid_player(player)}"


def border(side: int, x: int = 0, z: int = 0) -> list[str]:
    return [f"worldborder center {int(x)} {int(z)}", f"worldborder set {int(side)}"]


_SURFACE_TP = (1, 19, 4)  # « execute positioned over »


def _numbers(version: str) -> tuple[int, ...]:
    """« 1.19.4 » -> (1, 19, 4); « 26.4-rc-1 » -> (26, 4)."""
    head = re.match(r"\d+(?:\.\d+)*", version)
    return tuple(int(part) for part in head.group(0).split(".")) if head else ()


def supports_oldschool(version: str) -> bool:
    return _numbers(version) >= (26, 3)


PreloadMode = Literal["load", "generate", "none"]


def preload_mode(version: str) -> PreloadMode:
    """How the bases are made ready before a game (ADR 0052): ``forceload``
    exists since 1.13.1; from 1.8 to 1.10 a marker generates what is missing."""
    numbers = _numbers(version)
    if numbers >= (1, 13, 1):
        return "load"
    return "generate" if (1, 8) <= numbers < (1, 11) else "none"


def supports_chest_edit(version: str) -> bool:
    """``item replace block`` exists since 1.17."""
    return _numbers(version) >= (1, 17)


def supports_positions(version: str) -> bool:
    """Dimension is a namespaced string from Java 1.16 onwards."""
    return _numbers(version) >= (1, 16)


def join_player(master: str, target: str) -> str:
    return f"minecraft:tp {valid_player(master)} {valid_player(target)}"


def teleport(player: str, x: int, y: int, z: int) -> str:
    """Puts ``player`` on top of the block at x y z."""
    return f"minecraft:tp {valid_player(player)} {x + 0.5} {y + 1} {z + 0.5}"


def spread(player: str, x: int, z: int, version: str) -> list[str]:
    """Puts the player on the surface at x, z.

    From 1.19.4, ``positioned over`` lands on the top block, water included
    (``spreadplayers`` refuses water and fails over the ocean, seen on 26.3);
    the chunk is force-loaded around it, an unloaded one being refused.
    Before, ``spreadplayers`` is the only way."""
    name = valid_player(player)
    x, z = int(x), int(z)
    if _numbers(version) >= _SURFACE_TP:
        return [
            f"forceload add {x} {z}",
            f"execute positioned {x} 0 {z} positioned over motion_blocking run tp {name} ~ ~ ~",
            f"forceload remove {x} {z}",
        ]
    return [f"spreadplayers {x} {z} 0 1 false {name}"]


def set_base_typed(team: str, radius: int, block: str | None) -> str:
    """What the game master types (or clicks) in game: the plugin wants a player."""
    command = f"/fk team setBase {valid_team(team)} {_radius(radius)}"
    wall = _block(block)
    return f"{command} {wall}" if wall else command


def base_link(player: str, team: str, radius: int, block: str | None) -> str:
    """A chat line for the game master: one click places the team's base where they stand.

    Both click forms are given: ``click_event`` (1.21.5 and later) and
    ``clickEvent`` (earlier versions)."""
    command = set_base_typed(team, radius, block)
    return _link(player, command, f"Cliquez ici pour poser la base de l'équipe {team}")


def lock_link(master: str, day: int, duration: int, name: str) -> str:
    if not (
        1 <= day <= 99 and 1 <= duration <= 3600 and re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", name)
    ):
        raise RuleViolationError("fk_lock", "Invalid chest settings.")
    return _link(
        master, f"/fk chests add {day} {duration} {name}", f"Viser le coffre puis cliquer · {name}"
    )


def _link(player: str, command: str, label: str) -> str:
    message = [
        "",
        {"text": "[MineControl] ", "color": "light_purple"},
        {
            "text": label,
            "color": "red",
            "underlined": True,
            "click_event": {"action": "run_command", "command": command},
            "clickEvent": {"action": "run_command", "value": command},
        },
    ]
    return f"tellraw {valid_player(player)} {json.dumps(message, ensure_ascii=False)}"


Tool = Literal[
    "hud",
    "chests",
    "crystal",
    "starter",
    "potions",
    "score",
    "title",
    "line",
    "undo",
    "leave",
    "allow",
    "deny",
    "prefix",
]
_TOOLS: dict[str, tuple[str, str]] = {
    "chests": ("team chestsRoom enabled true", "Activer la gestion des salles des coffres"),
    "starter": ("game starterInv save", "Prendre mon inventaire comme équipement de départ"),
    "potions": ("rules disabledPotions", "Choisir les potions interdites"),
    "score": ("scoreboard edit", "Éditer le tableau des scores"),
    "undo": ("scoreboard undo", "Annuler la dernière modification du tableau"),
    "leave": ("scoreboard leaveEdit", "Quitter l'édition du tableau"),
}
_SCORE_TEXT = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9 _.,!?+:()%'\u2019-]{1,40}")


# Fixed templates only. The plugin resolves the placeholders, not MineControl.
HUD = [
    "&6&lFALLEN &f&lKINGDOM",
    "&eJour {D} &8| &f{H}h{M}",
    "&7Équipe &f{TEAM}",
    "&a{KILLS} élim. &8/ &c{DEATHS} morts",
    "&7Base &f{DIST} {ARROW}",
    "&6PvP &f{PVP?}",
    "&6Assauts &f{TNT?}",
    "&dNether &f{NETHER?}",
    "&5End &f{END?}",
]


def tool_link(player: str, tool: Tool, value: str, line: int, color: str) -> str:
    """Only predefined FK actions and bounded arguments, never a free-form command."""
    if tool == "hud" and 0 <= line < len(HUD):
        field = "setName" if not line else f"setLine {line - 1}"
        command = f"scoreboard {field} {HUD[line]}"
        label = "Titre de l'ATH" if not line else f"ATH · ligne {line}"
    elif tool in _TOOLS:
        command, label = _TOOLS[tool]
    elif tool == "crystal":
        command = f"team chestsRoom spawn {valid_team(value)}"
        label = f"Placer ici le cœur de la base {value}"
    elif tool in ("allow", "deny") and _BLOCK.fullmatch(value):
        command = f"rules {tool}Block {value}"
        label = f"Autoriser le bloc {value}" if tool == "allow" else f"Interdire le bloc {value}"
    elif tool == "prefix" and value in ("!", "$", "#", "@"):
        command, label = f"rules globalChatPrefix {value}", f"Préfixe de discussion globale {value}"
    elif (
        tool in ("title", "line")
        and _SCORE_TEXT.fullmatch(value)
        and value.strip()
        and 1 <= line <= 15
        and re.fullmatch("[0-9a-f]", color)
    ):
        # Shown 1 to 15 in MineControl; the plugin's setLine takes 0 to 14.
        field = "setName" if tool == "title" else f"setLine {line - 1}"
        command = f"scoreboard {field} &{color}{value}"
        label = (
            f"Modifier le titre · {value}"
            if tool == "title"
            else f"Modifier la ligne {line} · {value}"
        )
    else:
        raise RuleViolationError("invalid_fk_tool", "Invalid in-game action.")
    return _link(player, f"/fk {command}", label)


def game(action: GameAction) -> str:
    return f"fk game {action}"


def lang_fr() -> str:
    return "fk lang set fr"


def ocm_reload() -> str:
    return "ocm reload"


def force_old_combat(config_text: str) -> str | None:
    """OldCombatMechanics' config with only the « old » modeset for every world
    (nobody can switch back to the new combat); None when nothing changes."""
    match = _OCM_DEFAULT.search(config_text)
    if match is None or match.group(0).strip() == f"__default__: {_OCM_OLD_ONLY}":
        return None
    line = f"{match.group(1)}__default__: {_OCM_OLD_ONLY}"
    return config_text[: match.start()] + line + config_text[match.end() :]
