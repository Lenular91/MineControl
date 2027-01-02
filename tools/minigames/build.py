"""Build what MineControl installs on a minigames server, from one list of games.

    backend/.venv/Scripts/python -X utf8 tools/minigames/build.py <folder with the five plugin jars>

Writes ``minigames.zip`` (data pack, plugin settings, manifest) for the backend
and the players' resource pack. The plugins are never copied: the manifest only
holds the values that differ from the settings inside their jars.

Importing this module does nothing. The order of the steps matters: several of them complete the same lists (site.py).
"""

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":  # before anything of ours is loaded: see SOURCES_ONLY (atelier.py)
    sys.dont_write_bytecode, sys.pycache_prefix = True, os.path.abspath(os.devnull)

from jeux.liste import ALL, GAMES
from lobby import accueil, panneaux
from lobby.hub import hub
from moteur import archive, atelier, boucle, cache, greffons, monde, pose, regles, services, soiree, sortie
from moteur.arenes import FIGHTS
from moteur.site import Site
from outils.regles import course
from rendu import barres, menus

MAP = 33  # raise it when the drawn map changes
COURSE = 3  # the MAP that last changed the Jump: its records start again
WELLS_MAP = 11  # the same for the wells of the Dropper
REVISION = 55  # raise it with every change: MineControl then offers to update older servers


def fill(site: Site) -> None:
    """Everything but the drawings: what the files of the server say."""
    greffons.arenes(site)
    monde.monde(site)
    sortie.lit(site)
    sortie.spectateurs(site)
    pose.dessins(site)
    panneaux.panneaux(site)
    pose.construire(site)
    # the rules
    boucle.debut(site)
    accueil.portes(site)
    regles.simples(site)
    boucle.arenes(site)
    course.courses(site)
    regles.regles(site)
    regles.combats(site)
    boucle.reveillees(site)
    soiree.soiree(site)
    # the bars, and what is shared around the games
    barres.debut(site)
    boucle.seconde(site)
    barres.equipes(site)
    services.services(site)
    barres.barres(site)
    boucle.statuts(site)
    accueil.accueil(site)
    boucle.fin(site)
    greffons.accueil(site)
    menus.menus(site)


def build(jars: Path, kept: cache.Cache | None = None) -> None:
    """kept: the cache of the maps; without it, every map is drawn."""
    folder = Path(tempfile.mkdtemp(prefix="hanami-"))
    try:
        site = Site(
            folder, jars, {"MAP": MAP, "COURSE": COURSE, "WELLS_MAP": WELLS_MAP, "REVISION": REVISION}
        )
        site.maps, site.hub, site.spots, site.laid_hub = atelier.make(ALL, FIGHTS, lambda: hub(GAMES), kept)
        fill(site)
        archive.archive(site)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        folder.with_suffix(".zip").unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "plugins", type=Path, nargs="?", help="the folder of the five plugin jars, outside git"
    )
    parser.add_argument("--cache", action="store_true", help="use again the maps that have not changed")
    parser.add_argument("--clear-cache", action="store_true", help="forget them all, then stop")
    asked = parser.parse_args()
    if asked.clear_cache:
        print(f"cache: {cache.clear()} files removed")
        return
    if asked.plugins is None:
        parser.error("say where the plugin jars are")
    kept = cache.Cache() if asked.cache else None
    build(asked.plugins, kept)
    if kept:
        kept.tidy([g["id"] for g in ALL])
        print(kept.told())


if __name__ == "__main__":
    main()
