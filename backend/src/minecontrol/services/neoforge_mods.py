"""Mods of a NeoForge server (ADR 0026): ``META-INF/neoforge.mods.toml``, or
``META-INF/mods.toml`` for Minecraft 1.20.2 to 1.20.4, read as
``services/toml_mods.py`` says. A ``mods.toml`` made for Forge is told apart.
"""

from pathlib import Path

from minecontrol.db.models import ServerSoftware
from minecontrol.services.mods import MODS_DIR
from minecontrol.services.plugins import AddonKind, PluginInfo
from minecontrol.services.toml_mods import NEOFORGE, read_toml_mod

BUILT_IN = NEOFORGE.built_in


def read_neoforge_mod(path: Path) -> PluginInfo:
    return read_toml_mod(path, NEOFORGE)


NEOFORGE_MODS = AddonKind(
    folder=MODS_DIR,
    software=ServerSoftware.NEOFORGE,
    noun="mod",
    read=read_neoforge_mod,
    built_in=BUILT_IN,
    not_supported="mods_not_supported",
    not_a_file="not_a_mod",
    not_found="mod_not_found",
)
