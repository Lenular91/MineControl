"""The drawings of the arenas, and the commands that lay them, made on several processors at once."""

import sys
from concurrent.futures import ProcessPoolExecutor

from jeux.banniere.saisons import saisons as build_saisons
from jeux.bateaux.circuit import circuit as build_circuit
from jeux.bateaux.cratere import cratere as build_cratere
from jeux.bateaux.fonds import fonds as build_fonds
from jeux.bateaux.galaxie import galaxie as build_galaxie
from jeux.bateaux.matsuri import matsuri as build_matsuri
from jeux.bateaux.neige import neige as build_neige
from jeux.bedwars.iles import iles as build_iles
from jeux.block_party.estrade import estrade as build_estrade
from jeux.build_battle.jardins import jardins as build_jardins
from jeux.de_a_coudre.bassin import bassin as build_bassin
from jeux.dropper.niveaux import puits as build_puits
from jeux.elytres.dragon import dragon as build_dragon
from jeux.elytres.geant import geant as build_geant
from jeux.elytres.gorge import gorge as build_gorge
from jeux.elytres.neo import neo as build_neo
from jeux.elytres.vallee import vallee as build_vallee
from jeux.elytres.yomi import yomi as build_yomi
from jeux.gun_game.forges import forges as build_forges
from jeux.hanako.ecole import ecole as build_ecole
from jeux.hide_seek.maudit import maudit as build_maudit
from jeux.hide_seek.port import port as build_port
from jeux.hide_seek.village import village as build_village
from jeux.hikabrain.passerelle import passerelle as build_passerelle
from jeux.imposteur.navire import navire as build_navire
from jeux.jump.parcours import parcours as build_climb
from jeux.jump.spirale import jump as build_jump
from jeux.kamikakushi.bourg import bourg as build_bourg
from jeux.kamikakushi.foret import foret as build_foret
from jeux.liste import arena as build_arena
from jeux.loup_garou.hameau import hameau as build_hameau
from jeux.murder.ryokan import ryokan as build_ryokan
from jeux.peinture.encre import encre as build_encre
from jeux.pictionary.theatre import kamishibai as build_theatre
from jeux.rush.rivages import rivages as build_rivages
from jeux.telephone.maison import maison as build_maison
from jeux.tours.donjons import donjons as build_donjons
from jeux.towers.pagodes import pagodes as build_pagodes
from outils.pleins import FULL
from outils.regles import duels

build_hide = lambda g: {2: build_port, 3: build_maudit}.get(g.get("level"), build_village)(g)
TRACKS = (build_circuit, build_neige, build_matsuri, build_cratere, build_fonds, build_galaxie)
build_track = lambda g: TRACKS[g.get("level", 1) - 1](g)
build_kami = lambda g: build_foret(g) | build_bourg(g)  # the village is over the forest, higher than the fog
build_race = lambda g: (build_climb if "level" in g else build_jump)(g)
DRAW = {"course": build_race, "hide": build_hide, "murder": build_ryokan, "loup": build_hameau}
DRAW |= {"build": build_jardins, "dac": build_bassin, "dropper": build_puits}
DRAW |= {"hikabrain": build_passerelle, "bedwars": build_iles, "rush": build_rivages, "tours": build_donjons}
DRAW |= {"towers": build_pagodes, "hanako": build_ecole, "kamikakushi": build_kami, "bateaux": build_track}
SKIES = (build_vallee, build_dragon, build_gorge, build_neo, build_geant, build_yomi)
build_sky = lambda g: SKIES[g.get("level", 1) - 1](g)
DRAW |= {"party": build_estrade, "elytres": build_sky, "gun": build_forges, "peinture": build_encre}
DRAW |= {"banniere": build_saisons, "pictionary": build_theatre, "telephone": build_maison}
DRAW |= {"imposteur": build_navire}


LATE = (
    "lantern",
    "candle",
    "carpet",
    "petals",
    "tulip",
    "allium",
    "bluet",
    "lily",
    "short_grass",
    "fern",
    "firefly",
    "bush",
    "leaf_litter",
    "hanging_moss",
    "azalea",
    "banner",
    "vines",
    "hanging_roots",
    "cluster",
    "rod",
    "pot",
    "bell",
    "water",
    "lava",
    "light[",
)


def commands(B, base):
    """Few fill commands: hidden blocks get one material, then equal blocks are merged into boxes."""
    # half a bed alone goes, and falling water spreads: these are placed without waking their neighbours
    strict = lambda b: " strict" if "_bed[" in b or "water[level" in b else ""
    clear = lambda b: b.split("[")[0].split("{")[0] not in FULL
    hid = lambda x, y, z: all(
        (n in B and not clear(B[n]))
        for n in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1))
    )
    # but for the iron that a beacon needs under it, and what players break
    kept = {"iron_block", *duels.PLACED}
    C = {k: (base if b not in kept and not clear(b) and hid(*k) else b) for k, b in B.items()}
    done = set()
    out = ([], [], [], [])
    for k in sorted(C, key=lambda k: (k[1], k[2], k[0])):
        if k in done:
            continue
        x, y, z = k
        b = C[k]
        same = lambda c: C.get(c) == b and c not in done
        x2 = x
        while same((x2 + 1, y, z)) and x2 - x < 60:
            x2 += 1
        z2 = z
        while z2 - z < 60 and all(same((i, y, z2 + 1)) for i in range(x, x2 + 1)):
            z2 += 1
        y2 = y
        while y2 - y < 7 and all(same((i, y2 + 1, j)) for i in range(x, x2 + 1) for j in range(z, z2 + 1)):
            y2 += 1
        done.update((i, m, j) for i in range(x, x2 + 1) for m in range(y, y2 + 1) for j in range(z, z2 + 1))
        n = b.split("[")[0]
        w = (
            0
            if n in FULL
            else 3
            if "vines" in n or n == "amethyst_cluster" and "down" in b
            else 2
            if any(q in b for q in LATE) or n in ("bamboo",)
            else 1
        )
        out[w].append(
            f"setblock {x} {y} {z} {b}{strict(b)}"
            if (x, y, z) == (x2, y2, z2)
            else f"fill {x} {y} {z} {x2} {y2} {z2} {b}{strict(b)}"
        )
    out[3].sort(key=lambda c: -int(c.split()[2]))  # vines hang from the block above
    return out[0] + out[1] + out[2] + out[3]


def one(g):
    """The blocks of an arena, their commands, and what its drawing adds to « g »."""
    B = DRAW.get(g.get("of", g["id"]), DRAW.get(g["game"], build_arena))(g)
    copy = "of" in g and "level" not in g  # a room of a duel: the commands of the first one serve
    return B, [] if copy else commands({**B, **g.get("bridge", {})}, g["rock"][0][0]), g


def spread(work, items):
    """What « work » returns for each item, over eight processes."""
    main = sys.modules["__main__"]
    path = main.__dict__.pop("__file__", None)  # or each worker would run the whole script again
    try:
        with ProcessPoolExecutor(8) as pool:
            return list(pool.map(work, items))
    finally:
        if path:
            main.__file__ = path


def make(arenas):
    """(blocks, commands) by arena; fills each « g » with the places the rules need."""
    made = spread(one, arenas)
    for g, (_, _, told) in zip(arenas, made):
        g.clear()
        g.update(told)
    return tuple({g["id"]: made[k][n] for k, g in enumerate(arenas)} for n in (0, 1))
