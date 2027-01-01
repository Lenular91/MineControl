"""A copy of the generator with games and maps that do not exist, to see what gives way before the real ones come.

    catalogue.py <folder> --games 50              the 25 real games and 25 others, in each family in turn
    catalogue.py <folder> --games 60 --only craft  the others all in one family, which then has many pages
    catalogue.py <folder> --without craft          nobody in a family: its real games go to the one before
    catalogue.py <folder> --maps 9                 the Dropper with 9 maps more
    ... --ref c9f5c3c                              the same from an older version of the sources
    ... --plugins dist/outils-session/plugins      builds it too: the archive and the pack stay in <folder>

Nothing of the repository is written: <folder> is made, and must not exist. The other games are played like Spleef, on
a small arena of their own; they are only there to be counted, shown and woken up.
"""

import argparse
import io
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES = ("Lanterne", "Érable", "Grue", "Carpe", "Bambou", "Sakura", "Tambour", "Éventail", "Origami", "Temple")
ICONS = ("lantern", "oak_leaves", "feather", "salmon", "bamboo", "cherry_sapling", "jukebox", "paper", "map", "bell")
SCORES = '"""A game that does not exist."""\n\n\ndef profile(g, kit):\n    return [kit.most("mj_pr_t"), kit.feast]\n'


def copied(folder: Path, ref: str | None, whole: bool) -> Path:
    """The sources of the generator, those of now or of an older version, where they expect to be. whole: with the
    archive that is there and the maps already drawn, which only a build needs."""
    folder.mkdir(parents=True)
    wanted = ["tools/minigames", *(["backend/src/minecontrol/assets"] if whole else [])]
    if ref:
        command = ["git", "archive", ref, *wanted]
        found = subprocess.run(command, cwd=ROOT, check=True, capture_output=True)
        with tarfile.open(fileobj=io.BytesIO(found.stdout)) as tar:
            tar.extractall(folder, filter="data")
    else:
        skip = shutil.ignore_patterns("__pycache__", *([] if whole else [".cache"]))
        for name in wanted:
            shutil.copytree(ROOT / name, folder / name, ignore=skip)
    (folder / "resource-packs").mkdir()
    return folder / "tools/minigames"


def change(file: Path, old: str, new: str, count: int = 1) -> None:
    text = file.read_text("utf-8")
    assert text.count(old) == count, f"{file.name}: {text.count(old)} times « {old[:60]} »"
    file.write_text(text.replace(old, new), "utf-8")


def more_games(source: Path, many: int, families: list[str], first: int) -> list[str]:
    sheet = (source / "jeux/spleef/fiche.py").read_text("utf-8")
    sheet = re.sub(r"^    first=.*\n", "", sheet, flags=re.M)
    made = []
    for k in range(many):
        ident = f"faux{k + 1:02d}"
        kind = k % len(NAMES)
        text = sheet
        for old, new in (
            ('id="spleef"', f'id="{ident}"'),
            ('family="last"', f'family="{families[k % len(families)]}"'),
            ('arena="Spleef"', f'arena="Faux{k + 1:02d}"'),
            ('name="Spleef"', f'name="{NAMES[kind]} {k + 1}"'),
            ('icon="diamond_shovel"', f'icon="{ICONS[kind]}"'),
            ("x=-300", f"x={first + 400 * k}"),
            ("shovel=True", "shovel=False"),
        ):
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        (source / "jeux" / ident).mkdir()
        (source / "jeux" / ident / "fiche.py").write_text(text, "utf-8")
        (source / "jeux" / ident / "regles.py").write_text(SCORES, "utf-8")
        made.append(ident)
    names = "".join(f'    "{name}",\n' for name in made)
    listed = source / "jeux/liste.py"
    text = listed.read_text("utf-8")
    head, tail = text.split("GAMES = [import_module", 1)
    assert head.endswith(")\n")
    listed.write_text(f"{head[:-2]}{names})\nGAMES = [import_module{tail}", "utf-8")
    return made


def more_maps(source: Path, many: int, first: int) -> None:
    """Other maps of the Dropper, drawn like one of its own."""
    cards = "".join(
        f'        dict(map="{NAMES[k % len(NAMES)]} {k + 1}", draw="jeux.dropper.niveaux:puits", sky="hante", at={first + 400 * k},'
        f' about="Une carte qui n\'existe pas.", best="mj_record_puits_{7 + k}"),\n'
        for k in range(many)
    )
    change(source / "jeux/dropper/fiche.py", "    ],\n    flies=True", f"{cards}    ],\n    flies=True")
    for name, kept in (("niveaux.py", "LEVELS"), ("vignettes.py", "SCENES")):  # the same wells and pictures, again
        file = source / "jeux/dropper" / name
        text = file.read_text("utf-8")
        line = re.search(rf"^{kept} = .*$", text, re.M)
        file.write_text(f"{text[:line.end()]}\n{kept} = ({kept} * {many + 1})[: len({kept}) + {many}]{text[line.end():]}", "utf-8")


def emptied(source: Path, family: str) -> None:
    others = ("duel", "last", "course", "secret", "craft")
    at = others.index(family)
    for sheet in (source / "jeux").glob("*/fiche.py"):
        text = sheet.read_text("utf-8")
        sheet.write_text(text.replace(f'family="{family}"', f'family="{others[at - 1]}"'), "utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--games", type=int, default=25, help="how many in all")
    parser.add_argument("--maps", type=int, default=0, help="how many more for the Dropper")
    parser.add_argument("--only", help="the family of every other game")
    parser.add_argument("--without", help="the family that nobody has")
    parser.add_argument("--ref", help="a commit, instead of the files of now")
    parser.add_argument("--plugins", type=Path, help="the folder of the plugin jars: builds the archive too")
    asked = parser.parse_args()
    if asked.folder.exists():
        parser.error(f"{asked.folder} is there already")
    source = copied(asked.folder, asked.ref, bool(asked.plugins))
    families = [asked.only] if asked.only else ["duel", "last", "course", "secret", "craft"]
    real = len(list((source / "jeux").glob("*/fiche.py")))
    more_games(source, asked.games - real, families, 40_000)
    if asked.maps:
        more_maps(source, asked.maps, 90_000)
    if asked.without:
        emptied(source, asked.without)
    print(f"{asked.folder}: {asked.games} games, {asked.maps} maps more")
    if asked.plugins:
        command = [sys.executable, "-X", "utf8", str(source / "build.py"), str(asked.plugins.resolve()), "--cache"]
        sys.exit(subprocess.run(command, cwd=asked.folder, check=False).returncode)


if __name__ == "__main__":
    main()
