"""Mods of a Forge server (ADR 0027): ``META-INF/mods.toml``, read as
``services/toml_mods.py`` says. A NeoForge-only jar (``neoforge.mods.toml``,
or a ``mods.toml`` that needs NeoForge and not Forge) is told apart.
"""

from pathlib import Path

from minecontrol.db.models import ServerSoftware
from minecontrol.services.mods import MODS_DIR
from minecontrol.services.plugins import AddonKind, PluginInfo
from minecontrol.services.toml_mods import FORGE, read_toml_mod

BUILT_IN = FORGE.built_in


def read_forge_mod(path: Path) -> PluginInfo:
    return read_toml_mod(path, FORGE)


FORGE_MODS = AddonKind(
    folder=MODS_DIR,
    software=ServerSoftware.FORGE,
    noun="mod",
    read=read_forge_mod,
    built_in=BUILT_IN,
    not_supported="mods_not_supported",
    not_a_file="not_a_mod",
    not_found="mod_not_found",
)
