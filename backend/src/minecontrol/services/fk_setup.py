"""Fallen Kingdom servers: what a new one needs (ADR 0042).

A Fallen Kingdom server is a Paper server with the FallenKingdom plugin
(Modrinth, by syldium, never modified) and, for the 1.8 combat on a recent
version, OldCombatMechanics (Hangar). Both are installed with the server, by
the same verified path as Chunky; without them it is not a Fallen Kingdom
server, so their failure fails the installation.
"""

from minecontrol.db.models import FkCombat, PluginSource, ServerSoftware
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.performance_mods import PerformanceMod

LEGACY_VERSION = "1.8.8"
FK_PROPERTIES = {"white-list": "true", "enforce-whitelist": "true"}

_PAPER = frozenset({ServerSoftware.PAPER})
FALLEN_KINGDOM = PerformanceMod("wKYpobLb", "FallenKingdom", _PAPER)
OLD_COMBAT = PerformanceMod("OldCombatMechanics", "OldCombatMechanics", _PAPER, PluginSource.HANGAR)


def fk_addons(combat: FkCombat) -> tuple[PerformanceMod, ...]:
    if combat is FkCombat.MODERN_OLD_COMBAT:
        return (FALLEN_KINGDOM, OLD_COMBAT)
    return (FALLEN_KINGDOM,)


def check_fk_server(software: ServerSoftware, minecraft_version: str, combat: FkCombat) -> None:
    """A Fallen Kingdom server runs on Paper; the old combat means Minecraft 1.8.8."""
    if software is not ServerSoftware.PAPER:
        raise RuleViolationError("fk_needs_paper", "A Fallen Kingdom server runs on Paper.")
    legacy = minecraft_version.strip() == LEGACY_VERSION
    if (combat is FkCombat.LEGACY) != legacy:
        raise RuleViolationError(
            "fk_legacy_version",
            f"The old combat is Minecraft {LEGACY_VERSION}, and only that version.",
        )
