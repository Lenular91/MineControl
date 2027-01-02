"""Draws the windows of the menus from the sources, without the archive: half a minute instead of three.

    PY tools/dev/planche.py <folder of the five plugin jars> <out.png> [--only jeux bedwars] [--scale 2] [--no-pack] [--keep <folder>]

Each window gets likely arguments (« ARGS », else what the name of the argument says). --keep writes the windows and the files of the
pack in a folder, and reads them from there if it exists: to draw again without building.
"""

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/minigames"), str(ROOT / "tools/dev")]
sys.dont_write_bytecode, sys.pycache_prefix = True, os.path.abspath(os.devnull)

import fenetre  # noqa: E402

GAMES = ["tnt_run", "bedwars", "imposteur", "jump", "elytres", "de_a_coudre"]
ITEMS = ["tnt", "red_bed", "ender_eye", "feather", "elytra", "heart_of_the_sea"]
ARGS = {
    "mj_jeux": {"tete": "moment", "compte": "jeux", "v": "rien", "j": 3, "avant": 0, "apres": 0}
    | {f"e{k}": (2, 3, 4, 1, 1, 1)[k - 1] for k in range(1, 7)}
    | {f"d{k}": GAMES[k - 1] for k in range(1, 7)}
    | {f"m{k}": ITEMS[k - 1] for k in range(1, 7)},
    "mj_profil": {"pt": 1284, "lpt": 4, "vt": 96, "lvt": 2, "ti": "Âme du jardin", "tt": 2, "jf": 4, "jn": 212},
    "mj_profil_vue": {"fi": 0, "s2": 2} | {f"s{k}": int(k in (1, 4, 7, 10, 11, 13, 19, 23)) for k in range(1, 29) if k != 2},
    "mj_profil_duel": {"p10": 128, "lp10": 3, "v10": 41, "lv10": 2},
    "mj_hasard": {"d": "peinture", "y": "Pour ton groupe de 3", "m": "pink_dye"},
}


def build(jars, folder):
    import build as sources
    from jeux.liste import ALL, GAMES
    from lobby.hub import hub
    from moteur import atelier, cache
    from moteur.arenes import FIGHTS
    from moteur.site import Site
    from rendu import fenetres

    made = Path(tempfile.mkdtemp(prefix="hanami-"))
    try:
        site = Site(made, jars, {k: getattr(sources, k) for k in ("MAP", "COURSE", "WELLS_MAP", "REVISION")})
        site.maps, site.hub, site.spots, site.laid_hub = atelier.make(ALL, FIGHTS, lambda: hub(GAMES), cache.Cache())
        sources.fill(site)
        for path, what in (site.letters.files(fenetres.light) | fenetres.files()).items():
            file = folder / "pack" / path
            file.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(what, dict):
                file.write_text(json.dumps(what, ensure_ascii=False), "utf-8")
            else:
                what.save(file, "PNG", optimize=True, **({"transparency": what.info["transparency"]} if "transparency" in what.info else {}))
        shutil.copytree(site.menus / "inventories", folder / "windows")
    finally:
        shutil.rmtree(made, ignore_errors=True)


def likely(window, name):
    """Arguments for a window that nobody described."""
    known, out = ARGS.get(name, {}), {}
    for key in re.findall(r"%zmenu_argument_(\w+?)%", json.dumps(window)):
        letter, number = re.match(r"([a-z]+)(\d*)", key).groups()
        k = int(number or 0)
        out[key] = known.get(key, {"e": k % 3, "w": k % 4 * 2, "n": k % 3 and k, "f": k % 2, "c": k % 3, "s": k % 3, "t": k % 3, "v": k % 3, "lp": 1, "lv": 1, "lpt": 1, "lvt": 1, "nom": "Hanako", "ti": "Plume", "su": 9, "a": 3, "m": "paper", "j": "Hanako"}.get(letter, k % 5))
    return out | known


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("jars", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--only", nargs="*")
    p.add_argument("--scale", type=int, default=2)
    p.add_argument("--no-pack", action="store_true")
    p.add_argument("--keep", type=Path)
    p.add_argument("--across", type=int, default=4)
    a = p.parse_args()
    folder = a.keep or Path(tempfile.mkdtemp(prefix="hanami-fenetres-"))
    if not (folder / "windows").exists():
        build(a.jars, folder)
    versions = Path(os.environ.get("APPDATA", "")) / ".minecraft/versions"
    client = sorted(versions.glob("26.*/26.*.jar"))[-1]
    read = lambda path: (folder / "pack" / path).read_bytes() if not a.no_pack and (folder / "pack" / path).exists() else None
    shown = []
    with zipfile.ZipFile(client) as jar:
        for file in sorted((folder / "windows").glob("*.yml")):
            window = yaml.safe_load(file.read_text("utf-8"))
            if "minijeux:hanami" not in window["name"] or (a.only and not any(re.fullmatch(f"mj_{one}", file.stem) for one in a.only)):
                continue
            shown.append((file.stem, fenetre.draw(window, likely(window, file.stem), read, jar, a.scale, not a.no_pack)))
    wide = max(im.width for _, im in shown)
    rows = [shown[k : k + a.across] for k in range(0, len(shown), a.across)]
    sheet = Image.new("RGB", (wide * min(a.across, len(shown)), sum(max(im.height for _, im in row) for row in rows)))
    y = 0
    for row in rows:
        for k, (name, im) in enumerate(row):
            sheet.paste(im, (k * wide, y))
            ImageDraw.Draw(sheet).text((k * wide + 4, y + 4), name, fill="white")
        y += max(im.height for _, im in row)
    sheet.save(a.out)
    print(len(shown), "windows")
    if not a.keep:
        shutil.rmtree(folder)


if __name__ == "__main__":
    main()
