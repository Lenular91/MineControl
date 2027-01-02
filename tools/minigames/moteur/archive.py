"""The two files of a build: the archive that MineControl installs, and the texture pack of the players."""

import json
import os
import re
import shutil
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from jeux.liste import ALL, FAMILIES, GAMES
from lobby import banniere, couronne, personnages
from moteur import partage
from moteur.arenes import BASE_OF, HALLS, MOST, RACES, SHOWN
from moteur.commun import GAME_VERSION, NAME, NS, J
from moteur.plan import found
from outils.regles import monstres, trousse
from rendu import fenetres, glace, hud

REPO = Path(__file__).resolve().parents[3]
BUNDLE = REPO / "backend/src/minecontrol/assets/minigames.zip"
PACKS = REPO / "resource-packs"
PACK_URL = "https://raw.githubusercontent.com/Lenular91/MineControl/main/resource-packs/"
PACK_MOST, PACK_WARNS = 5_000_000, 4_500_000  # bytes: what the players are promised, and when the build starts to worry
# Tested together, so pinned: Modrinth project, version
PLUGINS = {
    "BattleArena": ("ZivS3RMR", "aVIe2TqG"),
    "ArenaSpleef": ("Fhmq1alH", "6ia5BMR9"),
    "Akropolis": ("TSZZyvNu", "IPwPm1Da"),
    "zMenu": ("XPQ42u1g", "v6xNp3NN"),
    "TAB": ("gG7VFbG0", "mhcHVbI0"),
}


def changes(old, new, at=()):
    """[path, value] to set and paths to remove, to go from the plugin's file to ours."""
    put, gone = [], []
    for k in new:
        if k in old and isinstance(old[k], dict) and isinstance(new[k], dict) and new[k]:
            p, q = changes(old[k], new[k], (*at, k))
            put += p
            gone += q
        elif k not in old or old[k] != new[k]:
            put.append([[*at, k], new[k]])
    return put, gone + [[*at, k] for k in old if k not in new]


# A plan belongs to the world where it is made: cancelled from another one, « back to the lobby in 8 seconds » still
# came true, for the players of the next game. What is ever cancelled is always planned, and cancelled, in the same one.
CANCELLED = re.compile(
    rf"(?<!overworld run )schedule (?=(?:function|clear) {NS}:(?:[\w$()]+/(?:sortie|fete)|construire|soiree/entrer_\w+)\b)"
)
planned = lambda t: CANCELLED.sub("execute in minecraft:overworld run schedule ", t)
count = lambda texts: sum(one.count("\n") for one in texts)


def put(made, file):
    """Puts a finished file in its place at once: a build that is interrupted leaves the one before, whole."""
    file.parent.mkdir(exist_ok=True)
    part = file.with_name(f"{file.name}.{os.getpid()}.part")
    try:
        shutil.move(made, part)
        os.replace(part, file)
    finally:
        part.unlink(missing_ok=True)


def weighed(size):
    """Says what the pack of the players weighs, warns when it comes near to what they are promised, and stops the build beyond."""
    told = f"texture pack: {size / 1e6:.2f} MB, the limit is {PACK_MOST / 1e6:g} MB"
    if size >= PACK_MOST:
        raise SystemExit(f"{told}: too heavy, nothing was written")
    return f"WARNING, {told}: it is time to lighten it" if size >= PACK_WARNS else told


def textures(site):
    """The pack of the players, named after its checksum: (name, checksum)."""
    raw_pack = site.folder / "textures.zip"
    of_games = {}
    for g in GAMES:
        for module in g.get("textures", ()):
            of_games |= found(module).files(fenetres.light)
    h = hud.build(
        raw_pack,
        fenetres.files()
        | site.letters.files(fenetres.light)
        | trousse.files()
        | personnages.files()
        | banniere.files(NAME)
        | couronne.files()
        | monstres.files(fenetres.light)
        | glace.files()
        | of_games,
    )
    print(weighed(raw_pack.stat().st_size))
    name = f"minijeux-{h[:8]}.zip"
    put(raw_pack, PACKS / name)
    return name, h


def settings(site):
    """What changes in the files of the plugins; these files themselves stay out of the archive."""
    patches = []
    for path, (plugin, member, old) in site.settings.items():
        f = site.folder / path
        changed, gone = changes(old, yaml.safe_load(f.read_text("utf-8")))
        f.unlink()
        patches.append(
            {"path": path, "project_id": PLUGINS[plugin][0], "member": member, "set": changed, "remove": gone}
        )
    return patches


def manifest(patches, name, h, revision):
    """What MineControl reads first: the version, the plugins, the games and the settings of the server."""
    return {
        "revision": revision,
        "minecraft_version": GAME_VERSION,
        "plugins": [{"name": n, "project_id": p, "version_id": v} for n, (p, v) in PLUGINS.items()],
        "games": [
            {
                "id": g["id"],
                "name": g["name"],
                "category": FAMILIES[g["family"]][0],
                "description": " ".join(g["rules"]),
                "min_players": SHOWN(g),
                "max_players": MOST(g),
            }
            for g in GAMES
        ],
        # the other arenas of a game, in the order of the numbers that follow those of the games
        "rooms": [{"id": g["id"], "game": g["of"]} for g in ALL if "of" in g],
        "races": [{"id": g["id"], "game": BASE_OF(g), "map": g["map"]} for g in RACES],  # with a record
        "categories": [name for name, *_ in FAMILIES.values()],  # in the order of the compass
        # present and empty: no sample games, no sample menu
        "folders": ["plugins/BattleArena/arenas", "plugins/Akropolis/menus"],
        "patches": patches,
        "properties": {
            "level-type": "minecraft:flat",
            "generator-settings": json.dumps(
                {"layers": [{"block": "minecraft:air", "height": 1}], "biome": "minecraft:cherry_grove"}
            ),
            "generate-structures": "false",
            "allow-nether": "false",
            "force-gamemode": "true",
            "spawn-protection": "0",
            "view-distance": "10",
            "simulation-distance": "6",
            "resource-pack": PACK_URL + name,
            "resource-pack-sha1": h,
            "resource-pack-id": str(uuid.uuid5(uuid.NAMESPACE_URL, h)),
            "require-resource-pack": "true",
            "resource-pack-prompt": json.dumps(
                {"text": f"Affichage des mini-jeux : petit pack de textures, moins de {PACK_MOST // 1_000_000} Mo."}
            ),
        },
    }


def archive(site):
    """Both files. The texture pack goes first: the archive gives its name and its checksum."""
    fn = site.fn
    patches = settings(site)
    name, h = textures(site)
    told = J(manifest(patches, name, h, site.REVISION))
    made = site.folder.with_suffix(".zip")
    with zipfile.ZipFile(made, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        entry = lambda n, data: out.writestr(
            zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED, 9
        )
        entry("manifest.json", told)
        files = [f for f in sorted(site.folder.rglob("*")) if f.is_file()]
        with ThreadPoolExecutor(16) as pool:  # Windows checks each of the 7,000 files when it is read
            content = dict(
                zip((f.relative_to(site.folder).as_posix() for f in files), pool.map(Path.read_bytes, files))
            )
        # What the rooms and the maps of a game have in common is written once (partage.py)
        ours = fn.relative_to(site.folder).as_posix() + "/"
        text = lambda name: content[name].decode("utf-8")
        written = {
            name: name.removeprefix(ours).removesuffix(".mcfunction")
            for name in content
            if name.startswith(ours) and name.endswith(".mcfunction")
        }
        shared = partage.share(
            {short: planned(text(name)) for name, short in written.items()},
            {some[0]: some for g in GAMES for some in partage.groups([o["id"] for o in HALLS(g)])},
            [told, *(text(name) for name in content if name.endswith((".json", ".yml")))],
        )
        content = {name: data for name, data in content.items() if name not in written} | {
            f"{ours}{short}.mcfunction": one.encode("utf-8") for short, one in shared.items()
        }
        for path, data in sorted(content.items()):
            entry("files/" + path, data)
    put(made, BUNDLE)
    print("lignes", count(shared.values()))
    print("bundle", BUNDLE.stat().st_size, "octets, pack", name)
