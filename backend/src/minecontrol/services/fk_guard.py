"""Nobody breaks the map of a Fallen Kingdom before the game (ADR 0078).

Until the game starts, the plugin lets everybody break and place anywhere. MineControl then puts
the players in adventure mode, the game master aside: they prepare the map. At the start, the
plugin puts those who have a team in survival mode; MineControl does it for the others and for
who comes late.
"""

from minecontrol.services import fk_commands as fk


def _old(version: str) -> bool:
    return fk.version_numbers(version) < (1, 13)


def shut(version: str, player: str) -> str:
    mode = "2" if _old(version) else "adventure"
    return f"minecraft:gamemode {mode} {fk.valid_player(player)}"


def opened(version: str) -> str:
    """For all those left in adventure mode. A creative or a dead player keeps their mode."""
    if _old(version):
        return "minecraft:gamemode 0 @a[m=2]"
    return "minecraft:gamemode survival @a[gamemode=adventure]"
