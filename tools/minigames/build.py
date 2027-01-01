"""Build what MineControl installs on a minigames server, from one list of games.

    backend/.venv/Scripts/python -X utf8 tools/minigames/build.py <folder with the five plugin jars>

Writes ``minigames.zip`` (data pack, plugin settings, manifest) for the backend
and the players' resource pack. The plugins are never copied: the manifest only
holds the values that differ from the settings inside their jars.

Importing this module does nothing. The order of the steps matters: several of them complete the same lists (site.py).
"""

import argparse
import shutil
import tempfile
from pathlib import Path

from jeux.liste import ALL, GAMES
from jeux.spleef import regles as spleef
from jeux.tnt_run import regles as tnt_run
from lobby import accueil, panneaux
from lobby.hub import hub
from moteur import archive, atelier, boucle, greffons, monde, pose, regles, services, soiree, sortie
from moteur.site import Site
from outils.regles import course
from rendu import barres, menus

MAP = 33  # raise it when the drawn map changes
COURSE = 3  # the MAP that last changed the Jump: its records start again
WELLS_MAP = 11  # the same for the wells of the Dropper
REVISION = 53  # raise it with every change: MineControl then offers to update older servers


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
    tnt_run.regles(site)
    spleef.regles(site)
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


def build(jars: Path) -> None:
    folder = Path(tempfile.mkdtemp(prefix="hanami-"))
    try:
        site = Site(
            folder, jars, {"MAP": MAP, "COURSE": COURSE, "WELLS_MAP": WELLS_MAP, "REVISION": REVISION}
        )
        site.blocks, site.commands = atelier.make(
            ALL
        )  # also adds to each arena the places that its rules need
        site.hub, site.spots = hub(GAMES)
        fill(site)
        archive.archive(site)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        folder.with_suffix(".zip").unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("plugins", type=Path, help="the folder of the five plugin jars, outside git")
    build(parser.parse_args().plugins)


if __name__ == "__main__":
    main()
