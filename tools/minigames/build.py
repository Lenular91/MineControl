"""Build what MineControl installs on a minigames server, from one list of games.

    uv run --project ../../backend python build.py <folder with the four plugin jars>

Writes ``minigames.zip`` (data pack, plugin settings, manifest) for the backend
and the players' resource pack. The plugins are never copied: the manifest only
holds the values that differ from the settings inside their jars.
"""

import json
import re
import shutil
import sys
import tempfile
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import yaml

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
JARS = Path(sys.argv[1])
S = Path(tempfile.mkdtemp())
NS = "minijeux"
GAME_VERSION = "26.1.2"
BUNDLE = REPO / "backend/src/minecontrol/assets/minigames.zip"
PACKS = REPO / "resource-packs"
PACK_URL = "https://raw.githubusercontent.com/Lenular91/MineControl/main/resource-packs/"
# Tested together, so pinned: Modrinth project, version
PLUGINS = {
    "BattleArena": ("ZivS3RMR", "aVIe2TqG"),
    "ArenaSpleef": ("Fhmq1alH", "6ia5BMR9"),
    "Akropolis": ("TSZZyvNu", "IPwPm1Da"),
    "zMenu": ("XPQ42u1g", "v6xNp3NN"),
    "TAB": ("gG7VFbG0", "mhcHVbI0"),
}
BASE = {}


def base(plugin, member, path=None):
    """A settings file as the plugin ships it, remembered to store only our changes. path: where it goes."""
    jar = next(j for j in JARS.glob("*.jar") if j.name.lower().startswith(plugin.lower()))
    text = zipfile.ZipFile(jar).read(member).decode("utf-8")
    BASE[f"plugins/{plugin}/{path or member}"] = (plugin, member, yaml.safe_load(text))
    return text


import armes
import armurerie
import atelier
import bal
import avis
import banniere
import bateaux
from arenas import ALL, FAMILIES, GAMES, G
from atelier import FULL, commands
from batir import rules as build_rules
from batir import when as build_when
import bedwars
import cartes
import couronne
import ciel
import classement
import duels
import fenetres
import efface
import fantome
import fondateur
import glace
import groupes
import hikabrain
import metal
import annonces
import epreuves
import imposteur
import mobilier
import navire
import numeros
import monstres
import etendard
import peinture
import ombres
import partage
import personnages
import pictionary
import places
import profil
import quartiers
import records
import rejouer
import rush
import salles
import sculpture
import sons
import structures
import telephone
import titres
import toile
import tours
import towers
import trousse
import veille
import visages
import voltige
from hide import SOUNDS
from hide import mark as hide_mark
from hide import own as hide_own
from hide import rules as hide_rules
from hide import when as hide_when
from hub import BELL, FALLS, GROVE, LANDING, PAG, POOL, RING, RP, TEA, hub
from hanako import rules as hanako_rules
from hanako import when as hanako_when
from kamikakushi import rules as kami_rules
from kamikakushi import when as kami_when
from murder import rules as murder_rules
from murder import when as murder_when
from loup import MENUS as LOUP_MENUS
from loup import NOTHING, POISON, SAVE
from loup import SIX as LOUP_PLAYERS
from loup import rules as loup_rules
from loup import when as loup_when
from plongeon import rules as dac_rules
from plongeon import when as dac_when

ARENAS, LINES = atelier.make(ALL)  # the blocks of each arena and their commands; also sets the balcony spot
LEAST = lambda g: g.get("least", 2)  # players needed to start
SHOWN = lambda g: g.get("players", LEAST(g))  # below, some games only let visit
RACES = [g for g in ALL if g["game"] == "course"]
HIDE = [g for g in ALL if g["game"] == "hide"]
MURDER = [g for g in GAMES if g["game"] == "murder"]
LOUP = [g for g in GAMES if g["game"] == "loup"]
BUILD = [g for g in GAMES if g["game"] == "build"]
DAC = [g for g in GAMES if g["game"] == "dac"]
HANAKO = [g for g in GAMES if g["game"] == "hanako"]
KAMI = [g for g in GAMES if g["game"] == "kamikakushi"]
PARTY = [g for g in GAMES if g["game"] == "party"]
PICTO = [g for g in GAMES if g["game"] == "pictionary"]
PHONE = [g for g in GAMES if g["game"] == "telephone"]
PALACE = [g for g in GAMES if g["game"] == "imposteur"]
PAINT = PICTO + PHONE  # they draw (toile.py)
BOATS = [g for g in RACES if "boxes" in g]  # races in a boat, gate after gate (bateaux.py)
AIR = [g for g in RACES if "rings" in g]  # races with wings, ring after ring (voltige.py)
LED = {g["id"]: bateaux for g in BOATS} | {g["id"]: voltige for g in AIR}  # the module that leads those races
WELLS = [g for g in RACES if "water" in g]  # races downwards: into the water, not onto a summit
DUEL = {
    "hikabrain": hikabrain,
    "bedwars": bedwars,
    "rush": rush,
    "tours": tours,
    "towers": towers,
    "peinture": peinture,
    "banniere": etendard,
}  # teams that fight: their rules (duels.py), by game
SKY = {
    "hikabrain": "passerelle",
    "bedwars": "archipel",
    "rush": "rivages",
    "tours": "donjons",
    "towers": "pagodes",
    "peinture": "encre",
    "banniere": "momiji",
}  # the biome over their map (ciel.py)
DUELS = [g for g in ALL if g["game"] in DUEL]  # each of their rooms
GUN = [g for g in GAMES if g["game"] == "gun"]  # everybody for themselves, with the fights of the duels
FIGHTS = DUELS + GUN
BASE_OF = lambda g: g.get("of", g["id"])  # the game a room belongs to
HALLS = lambda g: [o for o in ALL if BASE_OF(o) == g["id"]]
VAST = [g for g in ALL if g.get("asleep")]  # too large, or too many, to stay loaded for nobody
MAPPED = [g for g in ALL if "maps" in g]  # played on several maps, chosen at the gate (cartes.py)
DRAWN = [g for g in ALL if "of" not in g or g in MAPPED]  # the rooms of a duel are copies of the first one
NUMBER = {g["id"]: k for k, g in enumerate(ALL, 1)}
assert len(ALL) <= numeros.MOST and len(GAMES) < 100  # the founder's orders count the games by 100
SIDES = lambda g: [salles.sides(size, len(g["bases"])) for size in g["modes"]]  # 1v1, 2v2...
FLYING = (
    MURDER + LOUP + BUILD + HANAKO + KAMI + WELLS + BOATS + AIR + PAINT + PALACE + FIGHTS
)  # who watches flies: walls would hide everything from the balcony
LATE_JOIN = (
    HIDE + MURDER + LOUP + BUILD + DAC + HANAKO + KAMI + PARTY + PAINT + PALACE + FIGHTS
)  # their rules say what a late player does
AREA = lambda g: max(70, g["half"])  # from the middle of an arena, what belongs to it
OWN = RACES + LATE_JOIN  # our own rules: the arena only knows who is in, and ends when it is empty
HUB, SPOTS = hub(GAMES)
DIM = NS + ":arenes"
WORLD = "world_" + NS + "_arenes"
SPAWN = "0.5 101 9.5"
SLOTS = 20
GATHER = lambda g: 10 if g in RACES else 20  # seconds before the start: a race needs no team
MOST = lambda g: g.get("most", SLOTS)  # how many can play (places.py)
NAME, KANJI = "Hanami", "花見"  # the lobby's name, wherever players read it
MAP = 32  # raise it when the drawn map changes
COURSE = 3  # the MAP that last changed the Jump: its records start again
WELLS_MAP = 11  # the same for the wells of the Dropper
REVISION = 52  # raise it with every change: MineControl then offers to update older servers
_SC = dict(zip("abcdefghijklmnopqrstuvwxyz", "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ"))
SC = lambda t: "".join(_SC.get(c, c) for c in t.lower())  # small capitals, readable without a resource pack
W = lambda p, t: (
    p.parent.mkdir(parents=True, exist_ok=True),
    p.write_text(t, encoding="utf-8", newline="\n"),
)
J = lambda o: json.dumps(o, ensure_ascii=False, indent=1)
SNBT = lambda o: json.dumps(o, ensure_ascii=False)

# ---------------------------------------------------------------- plugin settings
ba = S / "plugins/BattleArena"
sp = S / "plugins/ArenaSpleef"


# The lobby's double jump is a right to fly, given again on the way to an arena: only a real change of game
# mode takes it away. Those who wait or watch lose it within a second (« sol »).
GROUNDED = ["change-gamemode{gamemode=survival}", "change-gamemode{gamemode=adventure}"]


def arena(g):
    decay, own = g["game"] == "decay", g in OWN
    phase = lambda k: (
        "run-command{command=function %s:phase/%s_%d;source=console}" % (NS, g["id"], k)
    )  # tells the data pack
    # « Bob has 2 [mj_rang] » in the console: MineControl keeps the scores of the evening
    console = lambda c: "run-command{command=%s;source=console}" % c
    rank = lambda how: [
        console('function %s:soiree/%s_%s {nom:"%%player%%"}' % (NS, how, g["id"])),
        console("scoreboard players get %player% mj_rang"),
    ]
    place = lambda n: [
        console(f"scoreboard players set %player% mj_lieu {n}"),
        console("scoreboard players get %player% mj_lieu"),
    ]
    number = NUMBER[g["id"]]  # where a player is (numeros.py)
    return {
        "name": g["arena"],
        "mode": "Spleef",
        "type": "Match",
        "team-options": {
            "named-teams": False,
            "team-size": 1,
            "team-amount": f"{LEAST(g)}-{g['most']}" if "most" in g else f"{LEAST(g)}+",
            "team-selection": "none",
        },
        "modules": ["scoreboards"],
        # in a duel one dies for good and comes back: the game counts, not the arena
        "lives": {"enabled": True, "amount": 100000} if g in FIGHTS else {"enabled": False},
        "victory-conditions": {
            "teams-alive": {"amount": 0 if own else 1},
            "time-limit": {"time-limit": f"{g.get('minutes', 5)}m"},
        },
        "layer-decay-delay": "10m" if decay else "2m",
        "layer-decay-time": "1m",
        "game": "bow_spleef" if decay or own else g["game"],  # bow_spleef: no floor rule of its own
        "events": {
            "on-join": [
                "store{types=all}",
                "change-gamemode{gamemode=adventure}",
                "teleport{location=waitroom}",
                *place(number),
            ],
            # Watching happens on the balcony, in adventure mode, with the same way out as players
            "on-spectate": [
                "store{types=all}",
                "change-gamemode{gamemode=adventure}",
                "teleport{location=spectator}",
                *place(numeros.BALCONY + number),
                # walls hide everything from the balcony
                *(
                    [console(f"execute as %player% at @s run function {NS}:{g['id']}/regarde")]
                    if g in FLYING
                    else []
                ),
            ],
            "on-leave": [*rank("fin"), *place(0), "clear-effects", "restore{types=all}"],
            "on-death": [
                console(f"execute as %player% at @s run function {NS}:{g['id']}/mort"),
                "respawn",
            ]
            if g in FIGHTS
            else [
                *rank("fin"),
                "clear-inventory",
                "respawn",
                "delay{ticks=1}",
                "change-gamemode{gamemode=spectator}",
                "teleport{location=waitroom}",
                console(f"execute as %player% at @s run function {NS}:spectre/debut"),
            ],
        },
        # Without block-interact, a click with the bed is ignored when the player looks at a near block; adventure mode protects the blocks
        "options": [
            "block-break{enabled=false}",
            "block-place{enabled=false}",
            "block-drops{enabled=false}",
            "block-interact{enabled=true}",
            "item-drops{enabled=false}",
            "keep-inventory{enabled=true}",
            "keep-experience{enabled=true}",
            "damage-entities{option=never}",
            "damage-players{option=never}",
        ],
        "initial-phase": "waiting",
        "phases": {
            "waiting": {
                "allow-join": True,
                "next-phase": "countdown",
                "events": {"on-start": [phase(0)]},
            },
            "countdown": {
                "allow-join": True,
                "allow-spectate": True,
                "revert-phase": True,
                "next-phase": "ingame",
                "countdown-time": f"{GATHER(g)}s",
                "events": {
                    "on-start": [*([] if own else ["paste-layers"]), phase(1)],
                    "on-complete": [
                        "teleport{location=team_spawn}",
                        "play-sound{sound=block.note_block.pling;pitch=2;volume=1}",
                    ],
                },
            },
            "ingame": {
                "allow-join": g in LATE_JOIN,
                "allow-spectate": True,
                "next-phase": "victory",
                "options": ["block-interact{enabled=true}"]
                + (
                    [
                        "block-break{enabled=true}",
                        "block-place{enabled=true}",
                        "damage-entities{option=always}",  # to take back a frame or an armor stand
                    ]
                    if g in BUILD
                    else [
                        "block-break{enabled=true}",
                        "block-place{enabled=true}",
                        "item-drops{enabled=true}",
                        "damage-players{option=always}",  # the teams of the game itself decide
                    ]
                    if g in DUELS
                    else [
                        "damage-players{option=always}",
                        "damage-entities{option=always}",  # the straw dummies of the training
                    ]
                    if g in GUN
                    else ["damage-entities{option=always}"]  # a left click on what one uses
                    if g in PALACE
                    else []
                ),
                "events": {
                    "on-start": [console(f"tag %player% add mj_vivant_{g['id']}")]
                    + (GROUNDED if own else GROUNDED[:1])
                    + (
                        [console(f"execute as %player% run function {NS}:spleef/pelle")]
                        if g["shovel"]
                        else []
                    )
                    + [phase(2)]
                },
            },
            "victory": {
                "allow-join": False,
                "allow-spectate": False,
                "next-phase": "waiting",
                "duration": "1s" if own else "5s",  # ours show who won before; zero is refused
                "events": {
                    "on-start": [phase(3)],
                    "on-complete": ["leave"],
                    "on-victory": [
                        *rank("gagne"),
                        "send-message{message=<green><bold>Bravo, tu as gagné !</bold></green>}",
                        "play-sound{sound=entity.player.levelup;pitch=1;volume=1}",
                    ],
                    "on-lose": [
                        "send-message{message=<red>Perdu, bien joué quand même !</red>}",
                        "play-sound{sound=block.anvil.place;pitch=0;volume=1}",
                    ],
                    "on-draw": [
                        *rank("fin" if own else "egal"),
                        "send-message{message=<yellow>%s</yellow>}"
                        % ("Temps écoulé, la partie est finie !" if own else "Égalité !"),
                        "play-sound{sound=block.beacon.deactivate;pitch=0;volume=1}",
                    ],
                },
            },
        },
    }


LOOK_FROM = lambda g: (
    g.get("look")
    or {"course": (180, 0), "hide": (180, 25), "murder": (180, 15)}.get(
        g["game"], (180, 25) if g in OWN else (0, 35)
    )
)  # what the balcony faces


def bounds(x1, y1, z1, x2, y2, z2):
    return {"min-x": x1, "min-y": y1, "min-z": z1, "max-x": x2, "max-y": y2, "max-z": z2}


def spawns(g):
    """One spot per player, on the edge of the top floor, facing the middle."""
    if "starts" in g:
        yaw = 90.0 if g in RACES else 180.0
        return [
            dict(x=x + 0.5, y=float(y), z=z + 0.5, yaw=float(own[0] if own else yaw), pitch=0.0)
            for x, y, z, *own in g["starts"]
        ]
    r, n = g["half"] - 2, SLOTS // 4
    y = max(g["layers"]) + 1
    out = []
    for i in range(n):
        d = -r + round(2 * r * i / n)
        for x, z, yaw in ((d, -r, 0), (r, d, 90), (-d, r, 180), (-r, -d, -90)):
            out.append(dict(x=g["x"] + x + 0.5, y=float(y), z=z + 0.5, yaw=float(yaw), pitch=0.0))
    return out


def gmap(g):
    x, h = g["x"], g["half"]
    wx, wy, wz = g["wait"]
    yaw, pitch = LOOK_FROM(g)
    wait = dict(x=wx + 0.5, y=float(wy), z=wz + 0.5, yaw=float(yaw), pitch=float(pitch))
    z0, y1 = g.get("span", (-h, 300))
    out = {
        "name": g["map"],
        "arena": g["arena"],
        "type": "static",
        "world": WORLD,
        "bounds": bounds(x - h - 2, 64, z0, x + h + 2, y1, h + 2),
        "spawns": {
            "waitroom": wait,
            "spectator": dict(wait),
            "team-spawns": {"Default": {"spawns": spawns(g)}},
        },
        "layers": [
            {"bounds": bounds(x - h, y, -h, x + h, y, h), "block-data": "minecraft:" + g["block"]}
            for y in g["layers"]
        ],
        "death-region": bounds(x - h - 1, 68, -h - 1, x + h + 1, 76, h + 1),
    }
    if g in OWN:
        del out["death-region"]  # nobody is out by falling
    return out


D = lambda o: yaml.safe_dump(o, allow_unicode=True, sort_keys=False, width=1000)
for g in ALL:
    W(sp / f"arenas/{g['id']}.yml", D(arena(g)))
    name = g["id"] if "level" in g else g["map"].lower()
    W(ba / f"maps/{g['arena'].lower()}/{name}.yml", D(gmap(g)))
c = yaml.safe_load(base("BattleArena", "config.yml"))
c["events"] = {}
W(ba / "config.yml", D(c))
c = yaml.safe_load(base("ArenaSpleef", "config.yml"))
c["projectiles-break-blocks"] = True  # only the snow of the arena: the plugin checks it
W(sp / "config.yml", D(c))
FR = {
    "arena-advanced-phase": "<yellow>C'est lancé !</yellow>",
    "arena-already-in-arena": "<red>Tu es déjà dans une partie !</red>",
    "arena-arena-with-name": "<red>Cette arène n'existe pas !</red>",
    "arena-error": "<red>Erreur en rejoignant la partie : {} !</red>",
    "arena-fight": "<green><bold>C'est parti !</bold></green>",
    "arena-full": "<red>La partie est pleine !</red>",
    "arena-joined": "<yellow>Tu as rejoint <gold>{}</gold> !</yellow>",
    "arena-left": "<yellow>Tu as quitté <gold>{}</gold>.</yellow>",
    "arena-kicked-player": "<red>Tu as été retiré de la partie !</red>",
    "arena-no-open-arenas": "<red>Aucune partie ouverte !</red>",
    "arena-no-open-maps-for-arena": "<red>Aucune carte pour ce jeu !</red>",
    "arena-not-in-arena": "<red>Tu n'es dans aucune partie !</red>",
    "arena-not-joinable": "<red>Partie en cours : attends la fin, ou regarde-la !</red>",
    "arena-not-spectatable": "<red>Impossible de regarder cette partie pour le moment !</red>",
    "arena-spectate": "<yellow>Tu regardes <gold>{}</gold>.</yellow>",
    "arena-starts-cancelled": "<red>Départ annulé : il n'y a plus assez de joueurs.</red>",
    "arena-starts-in": "<yellow>{} commence dans <gold>{}</gold> !</yellow>",
    "cannot-leave-arena": "<red>Tu ne peux pas sortir de l'arène !</red>",
    "command-no-permission": "<red>Tu n'as pas le droit d'utiliser cette commande !</red>",
    "util-second": "seconde",
    "util-seconds": "secondes",
    "util-minute": "minute",
    "util-minutes": "minutes",
}
W(ba / "messages.yml", D(FR))  # the plugin adds the others
GRAD = "<gradient:#ff9ecf:#c77dff><b>%s</b></gradient>"
nodes = {
    f"battlearena.command.{g['arena'].lower()}.{n}": {"description": f"{g['name']}: {n}", "default": True}
    for g in ALL
    for n in ("join", "join.map", "leave", "spectate")
}
nodes["minijeux.jamais"] = {"description": "Never granted: lets a menu act without opening", "default": False}
# Akropolis lets operators break, place and use the blocks of the lobby: in creative mode, a click broke
# the map. Paper reads this file before the plugins and keeps the first definition of a permission, so
# this group replaces the one of Akropolis.
nodes["akropolis.block.*"] = {
    "description": "The lobby stays as it is, for operators too",
    "default": True,
    "children": {f"akropolis.block.{n}": False for n in ("break", "place", "interact")},
}
nodes["akropolis.player.*"] = {
    "description": "Nobody hits anybody in the lobby, not even an operator",
    "default": True,
    "children": {"akropolis.player.pvp": False},
}
W(S / "permissions.yml", D(nodes))

# ---------------------------------------------------------------- data pack: menus and map
pack = S / "world/datapacks/minecontrol-minijeux"
if pack.exists():
    shutil.rmtree(pack)
W(
    pack / "pack.mcmeta",
    J(
        {
            "pack": {
                "description": "Lobby des mini-jeux (MineControl)",
                "min_format": [101, 0],
                "max_format": [101, 1],
            }
        }
    ),
)

# Second world, so that the hub plugin protects only the hub
W(
    pack / f"data/{NS}/dimension/arenes.json",
    J(
        {
            "type": f"{NS}:arenes",
            "generator": {
                "type": "minecraft:flat",
                "settings": {
                    "biome": "minecraft:the_void",
                    "layers": [{"block": "minecraft:air", "height": 1}],
                    "structure_overrides": [],
                },
            },
        }
    ),
)
W(pack / f"data/{NS}/dimension_type/arenes.json", J(ciel.dimension_type()))
OVER = {g["id"]: SKY.get(g["game"], ciel.MAPS.get(g["id"])) for g in DRAWN}  # the sky of each map
for name in sorted({*filter(None, OVER.values()), *(b[4] for g in DRAWN for b in g.get("biomes", ()))}):
    W(pack / f"data/{NS}/worldgen/biome/{name}.json", J(ciel.BIOMES[name]))
W(
    pack / f"data/{NS}/advancement/quitter.json",
    J(
        {
            "criteria": {
                "clic": {
                    "trigger": "minecraft:using_item",
                    "conditions": {"item": {"predicates": {"minecraft:custom_data": {"mj": "quitter"}}}},
                }
            },
            "rewards": {"function": f"{NS}:quitter"},
        }
    ),
)
W(
    pack / f"data/{NS}/advancement/fondateur.json",
    J(
        {
            "criteria": {
                "clic": {
                    "trigger": "minecraft:using_item",
                    "conditions": {"item": {"predicates": {"minecraft:custom_data": {"mj": "fondateur"}}}},
                }
            },
            "rewards": {"function": f"{NS}:fondateur/clic"},
        }
    ),
)
fn = pack / f"data/{NS}/function"
OUT = 'paper[custom_data~{mj:"quitter"}]'
# The way out: no window. A right click starts a 3 second countdown, another one cancels it.
# The trigger fires on every tick while the button is held, so only a click after a pause counts.
# Putting it away cancels it too: the wheel goes from the first slot to this one, and who holds the button to
# paint or to shoot would leave without knowing why.
bar = lambda *t: "title @s actionbar " + SNBT(list(t))
leave = f'function {NS}:menu {{menu:"mj_quitter"}}'
W(
    fn / "quitter.mcfunction",
    "\n".join(
        [
            f"advancement revoke @s only {NS}:quitter",
            "execute store result score #now mj_clic run time query gametime",
            "scoreboard players operation #ecart mj_clic = #now mj_clic",
            "scoreboard players operation #ecart mj_clic -= @s mj_clic",
            "scoreboard players operation @s mj_clic = #now mj_clic",
            f"execute unless score #ecart mj_clic matches 0..5 run function {NS}:retour/clic",
        ]
    )
    + "\n",
)
W(
    fn / "retour/clic.mcfunction",
    f"execute if score @s mj_retour matches 1.. run return run function {NS}:retour/annule\nscoreboard players set @s mj_retour 61\n",
)
W(
    fn / "retour/annule.mcfunction",
    "\n".join(
        [
            "scoreboard players reset @s mj_retour",
            bar({"text": "✖ ", "color": "red"}, {"text": SC("retour annulé"), "color": "gray"}),
            "playsound block.note_block.bass master @s ~ ~ ~ 0.7 0.8",
        ]
    )
    + "\n",
)
L = [
    f"execute unless items entity @s weapon.* {OUT} run return run function {NS}:retour/annule",
    "scoreboard players remove @s mj_retour 1",
]
for t, n in ((60, 3), (40, 2), (20, 1)):
    L += [
        f"execute if score @s mj_retour matches {t} run "
        + bar(
            {"text": SC("retour au hub dans") + " ", "color": "white"},
            {"text": str(n), "color": "#ff9ecf", "bold": True},
            {"text": "   " + SC("reclique pour annuler"), "color": "gray", "bold": False},
        ),
        f"execute if score @s mj_retour matches {t} run playsound block.note_block.hat master @s ~ ~ ~ 0.8 1.4",
    ]
L += [
    'execute if score @s mj_retour matches ..0 run title @s actionbar ""',
    f"execute if score @s mj_retour matches ..0 run {leave}",
    "execute if score @s mj_retour matches ..0 run scoreboard players reset @s mj_retour",
]
W(fn / "retour/tick.mcfunction", "\n".join(L) + "\n")
# Who is out watches in spectator mode, where no item works: two keys held for a second are the way out.
# Up and down at once: the player stays where they are meanwhile.
KEYS = ("sneak", "jump")
WATCH = (
    "gamemode=spectator,scores={mj_lieu=1..}"  # a murder and the wolves have spectators from the balcony too
)
WATCHING = WATCH + ",tag=!mj_pv_attend"  # not those who come back in a few seconds
BALCONY = lambda g: "{} {} {} {} {}".format(
    g["wait"][0] + 0.5, g["wait"][1], g["wait"][2] + 0.5, *LOOK_FROM(g)
)
W(
    pack / f"data/{NS}/predicate/partir.json",
    J(
        {
            "condition": "minecraft:entity_properties",
            "entity": "this",
            "predicate": {"type_specific": {"type": "minecraft:player", "input": dict.fromkeys(KEYS, True)}},
        }
    ),
)
W(
    pack / f"data/{NS}/predicate/vole.json",
    J(
        {
            "condition": "minecraft:entity_properties",
            "entity": "this",
            "predicate": {"flags": {"is_flying": True}},
        }
    ),
)
W(fn / "spectre/vole.mcfunction", "gamemode adventure @s\ngamemode spectator @s\n")
pressed = [{"keybind": f"key.{k}", "color": "#ff9ecf", "bold": True} for k in KEYS]
W(
    fn / "spectre/aide.mcfunction",
    bar(
        {"text": SC("maintiens") + " ", "color": "white"},
        pressed[0],
        {"text": " + ", "color": "gray"},
        pressed[1],
        {"text": " " + SC("pour quitter la partie"), "color": "white"},
    )
    + "\n",
)
W(
    fn / "spectre/debut.mcfunction",
    "\n".join(
        [
            "scoreboard players set @s mj_tenu 0",
            "title @s times 5 50 15",
            "title @s subtitle " + SNBT({"text": "vole où tu veux pour suivre la partie", "color": "white"}),
            "title @s title " + SNBT({"text": SC("éliminé !"), "color": "#ff7a7a", "bold": True}),
            "playsound block.note_block.bass master @s ~ ~ ~ 1 0.7",
            f"function {NS}:spectre/aide",
        ]
    )
    + "\n",
)
# What « veille » knows of their arena, so that the others cost them nothing: its balcony (b) and its box
W(
    fn / "spectre/rappel.mcfunction",
    "\n".join(veille.of(NS, "@s mj_lieu", f"function {NS}:spectre/place")) + "\n",
)
W(fn / "spectre/place.mcfunction", "$tp @s $(b)\n")
W(
    fn / "spectre/tient.mcfunction",
    "$execute unless entity @s[x=$(x),y=$(y),z=$(z),dx=$(l),dy=$(h),dz=$(l)] run tp @s $(b)\n",
)


def flown(g):
    """Where the spectators of an arena may fly, and where they come back to."""
    w = AREA(g)
    return {"b": BALCONY(g), "x": g["x"] - w, "y": 30, "z": -w, "l": 2 * w, "h": 320 if g in VAST else 250}


L = [
    *veille.of(NS, "@s mj_lieu", f"function {NS}:spectre/tient"),
    f"execute unless predicate {NS}:partir if score @s mj_tenu matches 1.. run function {NS}:spectre/aide",
    f"execute unless predicate {NS}:partir run return run scoreboard players set @s mj_tenu 0",
    "scoreboard players add @s mj_tenu 1",
]
for k in range(4):
    L += [
        f"execute if score @s mj_tenu matches {5 * k + 1} run "
        + bar(
            {"text": SC("retour au hub") + "  ", "color": "white"},
            {"text": "■" * (k + 1), "color": "#ff9ecf"},
            {"text": "■" * (3 - k), "color": "dark_gray"},
        ),
        f"execute if score @s mj_tenu matches {5 * k + 1} run playsound block.note_block.hat master @s ~ ~ ~ 0.8 1.4",
    ]
L += [
    'execute if score @s mj_tenu matches 20 run title @s actionbar ""',
    f"execute if score @s mj_tenu matches 20 run {leave}",
]
W(fn / "spectre/tick.mcfunction", "\n".join(L) + "\n")

parts = []
stats = {}


def relative(lines, x):
    """The same commands, from the middle of the arena: one drawing serves all the rooms of a game."""
    out = []
    for line in lines:
        words = line.split(" ")
        for k in {"setblock": (1,), "fill": (1, 4), "fillbiome": (1, 4), "place": (3,), "execute": (3,)}[
            words[0]
        ]:
            words[k] = f"~{int(words[k]) - x or ''}"
        out.append(" ".join(words))
    return out


def emit(name, L, dim, at=(), size=4000):
    """at: the middle of each arena drawn that way, when the commands are relative. size: how many commands in one
    tick; each of them is heavy on a vast map, and players would time out while the game stands still."""
    stats[name] = len(L)
    slices = [[]]
    for line in L:
        if len(slices[-1]) >= size or slices[-1] and line.startswith("place "):  # one piece in a tick
            slices.append([])
        slices[-1].append(line)
    names = [f"pose/{name}_{i}" for i in range(len(slices))]
    for n, part in zip(names, slices):
        W(fn / f"{n}.mcfunction", "\n".join(part) + "\n")
    parts.extend((n, f"{dim} positioned {x} 0 0") for x in at for n in names)
    if not at:
        parts.extend((n, dim) for n in names)


def drawing(name, made):
    """The commands of a drawing: nearly all of it goes in structures, read once (structures.py)."""
    before, pieces, after = made
    laid = []
    for k, ((x, y, z), data, ((a, b, c), block)) in enumerate(pieces):
        piece = f"decor/{name}" + (f"/{k}" if len(pieces) > 1 else "")
        file = pack / f"data/{NS}/structure/{piece}.nbt"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        laid += [
            f"place template {NS}:{piece} {x} {y} {z}",
            # a server short of memory leaves a piece out, and says so in its log only
            f"execute unless block {a} {b} {c} minecraft:{block} run scoreboard players set #rate mj_n 1",
        ]
        PIECES.setdefault(name, []).append(piece)
    return [*before, *laid, *after]


PIECES = {}  # the structures of each drawing


def forget(name):
    """The game keeps a structure it has read until it stops: 52 bytes for each block, 360 MB for all the maps."""
    emit(
        f"oublie_{name}",
        [f'function {NS}:oublie {{n:"{piece}"}}' for piece in PIECES[name]],
        "minecraft:overworld",
    )


# A structure block that marks a corner drops the structure of its name when a signal reaches it
W(
    fn / "oublie.mcfunction",
    f'$setblock 0 -63 0 structure_block[mode=corner]{{mode:"CORNER",name:"{NS}:$(n)"}}\n'
    "setblock 0 -62 0 redstone_block\nsetblock 0 -62 0 air\nsetblock 0 -63 0 air\n",
)


# The lobby is drawn over the old one, which must go: trees, paths and islets may have moved
LAND = (-108, -105, 104, 88)  # what is loaded: at most 256 chunks
DEEP = min(y for _, y, _ in HUB)
top = max(y for _, y, _ in HUB)
top += (G - top) % 4  # by layers of four, one of which ends with the ground


def around(x1, z1, x2, z2, w):
    """An area without the square of 2w + 1 blocks in its middle."""
    return ((x1, z1, x2, -w - 1), (x1, w + 1, x2, z2), (x1, -w, -w - 1, w), (w + 1, -w, x2, w))


emit(
    "vide_hub",
    [
        f"fill {x} {y - 3} {z} {min(x + 63, x2)} {y} {min(z + 63, z2)} air"
        for y in range(top, DEEP - 1, -4)
        # who stands on the plaza meanwhile keeps the ground under their feet: it does not move
        for x1, z1, x2, z2 in (around(*LAND, 20) if y == G else (LAND,))
        for x in range(x1, x2 + 1, 64)
        for z in range(z1, z2 + 1, 64)
    ],
    "minecraft:overworld",
)
HELD = atelier.spread(
    structures.drawn, [commands(HUB, "stone")] + [LINES[g["id"]] + g.get("copy", []) for g in DRAWN]
)
emit("hub", drawing("hub", HELD[0]), "minecraft:overworld")
forget("hub")
SIZE = lambda g: 120 if g in VAST else 4000
START_OF = lambda g: (
    (g["x"] - 20, 56, g["x"] + 60, 104) if g in BOATS else (g["x"] - 56, -104, g["x"] + 40, -32)
)
ROOMS_AT = lambda g: [o["x"] for o in HALLS(g)] if g in DUELS else []
moved = lambda B, x: {(a - x, b, c): block for (a, b, c), block in B.items()}
for g in DUELS:
    first = next(o for o in GAMES if o["id"] == BASE_OF(g))
    assert moved(ARENAS[g["id"]], g["x"]) == moved(ARENAS[first["id"]], first["x"]), g["id"]


def wipe(g):
    """A drawing that changed: the old one must go, from the top so that no water is left falling."""
    cx, w = g["x"], g["half"]
    top = min(319, max(y for _, y, _ in ARENAS[g["id"]]) + 12)  # not over the top of the world
    deep = 64  # few commands: the game keeps every line in memory
    erase = [
        f"fill {x} {y + 1 - deep} {z} {min(x + 63, cx + w)} {y} {min(z + 63, w)} air"
        for y in range(top, 45, -deep)
        for x in range(cx - w, cx + w + 1, 64)
        for z in range(-w, w + 1, 64)
    ]
    if (
        g in VAST
    ):  # nothing to take away the first time: a game that looks at 70 million blocks for nothing stands still
        erase = [f"execute if score #{g['id']}_dessin mj_n matches 1 run {line}" for line in erase]
    at = ROOMS_AT(g)
    emit(f"vide_{g['id']}", relative(erase, cx) if at else erase, DIM, at, SIZE(g) // 4)


def lay(g):
    lines = drawing(g["id"], HELD[1 + DRAWN.index(g)])
    at = ROOMS_AT(g)
    emit(g["id"], relative(lines, g["x"]) if at else lines, DIM, at, SIZE(g))
    forget(g["id"])


def paint_sky(g):
    """From below the clouds to well above who watches."""
    if not OVER[g["id"]]:
        return
    cx, w = g["x"], AREA(g)
    high = 319 if g in VAST else 255
    sky = [
        f"fillbiome {x} 0 {z} {min(x + 63, cx + w)} {high} {min(z + 63, w)} {NS}:{OVER[g['id']]}"
        for x in range(cx - w, cx + w + 1, 64)
        for z in range(-w, w + 1, 64)
    ] + [
        "fillbiome {} {} {} {} {} {} {}:{}".format(
            x1, *(ys or (0, 255))[:1], z1, x2, *(ys or (0, 255))[1:], z2, NS, name
        )
        for x1, z1, x2, z2, name, *ys in g.get("biomes", ())
    ]
    at = ROOMS_AT(g)
    emit(f"ciel_{g['id']}", relative(sky, cx) if at else sky, DIM, at)


def squares(cx, w):
    """The parts of an area that can be loaded: 256 chunks at most for one command, or it loads nothing."""
    return [
        f"{x} {z} {min(x + 239, cx + w)} {min(z + 239, w)}"
        for x in range(cx - w, cx + w + 1, 240)
        for z in range(-w, w + 1, 240)
    ]


for g in DRAWN:  # one after the other, and loaded for that time only: together they would fill the memory
    held = [
        area
        for x in ROOMS_AT(g) or [g["x"]]
        for area in squares(x, g["half"] + 8 if g in VAST else max(AREA(g), g["half"]))
    ]
    emit(f"ouvre_{g['id']}", [f"forceload add {area}" for area in held], DIM, size=1)
    for work in (wipe, lay, paint_sky) if g in OWN else (lay, paint_sky):
        work(g)
    emit(f"ferme_{g['id']}", [f"forceload remove {area}" for area in held], DIM, size=1)
# What an arena needs to play: the rest of a vast map comes with its players
PLAYED_ON = {
    g["id"]: START_OF(g)
    if g in VAST
    else (g["x"] - max(40, g["half"]), -max(40, g["half"]), g["x"] + max(40, g["half"]), max(40, g["half"]))
    for g in ALL
}
SIGNS = {g["id"]: [] for g in ALL}  # what stands in each arena: put when it wakes up (veille.py)
T = "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[%sf,%sf,%sf]}"
deco = [
    "scoreboard players add #deco mj_n 1",  # each arena renews its own signs when it wakes up
    "execute in minecraft:overworld as @e[tag=mj_deco,distance=0..] at @s run function minijeux:efface",
    "execute in minecraft:overworld run kill @e[type=armor_stand,distance=0..]",
    "execute in minecraft:overworld run kill @e[type=item,distance=0..]",
    "clear @a lantern",
]
TXT = lambda x, y, z, size, text, tags="mj_deco": (
    f"summon text_display {x} {y} {z} "
    + "{Tags:["
    + tags
    + "],billboard:vertical,background:0,shadow:1b,view_range:2f,brightness:{sky:15,block:15},"
    + T % (size, size, size)
    + ",text:"
    + SNBT(text)
    + "}"
)
TURN = 5  # ticks between two orders to the icons of the lobby, that the client draws over a little longer
for (x, z), g in zip(SPOTS, GAMES):
    bed = g["icon"].endswith("_bed")  # two blocks long and off its middle, unless shown as in a window
    size = 2.6 if bed else 1.5
    deco += [
        f"summon item_display {x + 0.5} {G + 2.9} {z + 0.5} "
        + f'{{Tags:[mj_deco,mj_tourne_hub],teleport_duration:{TURN + 2},item:{{id:"minecraft:'
        + g["icon"]
        + '",count:1},'
        + ('item_display:"gui",' if bed else "")
        + T % (size, size, size)
        + "}",
        f"summon interaction {x + 0.5} {G + 1} {z + 0.5} "
        + "{Tags:[mj_deco,mj_"
        + g["id"]
        + "],width:3.2f,height:4f,response:1b}",
        TXT(
            x + 0.5,
            G + quartiers.height(g, x, z),
            z + 0.5,
            3,
            [{"text": SC(g["name"]), "color": g["color"], "bold": True}],
            "mj_deco,mj_titre_" + g["id"],
        ),
    ]
deco += [
    TXT(
        0.5,
        G + 19,
        -22.5,
        4.5,
        [
            {"text": f"✿ {SC(NAME)} {KANJI} ✿\n", "bold": True, "color": "#ff9ecf"},
            {"text": SC("ouvre ta boussole"), "color": "white", "bold": False},
        ],
    ),
]

SPIN = lambda x, y, z, icon, size: (
    f"summon item_display {x} {y} {z} "
    + '{Tags:[mj_deco,mj_spin],teleport_duration:2,brightness:{sky:15,block:15},item:{id:"minecraft:'
    + f'{icon}",count:1}},'
    + T % (size, size, size)
    + "}"
)
for g in MURDER:  # the bookcases one walks through: a picture where the wall has a hole
    SIGNS[g["id"]] += [
        f"execute in {DIM} run summon block_display {x} {y} {z} "
        + '{Tags:[mj_deco],block_state:{Name:"minecraft:bookshelf"}}'
        for x, y, z in g["false"]
    ]


# The record of each race, in front of its gate; kept by updates, unlike the other signs
RECORD = {"text": SC("record du parcours") + "\n", "color": "#ff9ecf", "bold": True}
for g in RACES:
    x1, y, z1, _, _, z2 = g["shutter"]
    tag = "mj_record_" + g["id"]
    text = TXT(
        *g.get("sign", (x1 - 1.5, y + 3.2, (z1 + z2 + 1) / 2)),
        1,
        [RECORD, {"text": SC("à prendre"), "color": "white"}],
        tag,
    )
    SIGNS[g["id"]] += [
        f"execute if score #{g['id']}_oubli mj_n matches 1 in {DIM} run kill @e[type=text_display,tag={tag}]",
        f"scoreboard players set #{g['id']}_oubli mj_n 0",
        f"execute in {DIM} unless entity @e[type=text_display,tag={tag}] run {text}",
    ]


# characters: still, silent, cannot be hurt; their clothes come from our pack (personnages.py)
def npc(x, y, z, yaw, name, sub, skin, head, hand, slim=False):
    held = {"head": head, "mainhand": hand}
    return (
        f"summon mannequin {x} {y} {z} "
        + "{Tags:[mj_deco,mj_pnj],immovable:1b,Invulnerable:1b,Silent:1b,NoGravity:1b,"
        + f"{classement.UNHARMED},Rotation:[{yaw}f,0f],{personnages.profile(skin, slim)},"
        + "CustomName:%s,CustomNameVisible:1b,description:%s,equipment:{%s}}"
        % (
            SNBT({"text": name, "color": "#ff9ecf", "bold": True}),
            SNBT({"text": sub, "color": "gray"}),
            ",".join(f"{part}:{personnages.worn(what)}" for part, what in held.items() if what),
        )
    )


from pagoda import F0, PITCH

px, pz = PAG
deco += [
    npc(
        px + 4.5,
        F0 + 1,
        pz + 12.5,
        -20,
        "Gardien",
        "Bienvenue à la pagode",
        "gardien",
        "casque",
        "iron_spear",
    ),
    npc(
        TEA[0] + 3.5,
        G + 2,
        TEA[1] + 2.5,
        90,
        "Marchande",
        "Maison de thé",
        "marchande",
        "chignon",
        "eventail",
        slim=True,
    ),
    npc(
        px + 2.5,
        F0 + 3 * PITCH + 1,
        pz - 3.5,
        0,
        "Maître du dojo",
        "Le dernier debout gagne",
        "maitre",
        "barbe",
        "katana",
    ),
]
for side, yaw, name, clan, hat in (
    (-2, -90, "Akane", "Clan rouge", "queue"),
    (2, 90, "Aoi", "Clan bleu", "kasa_nuit"),
):  # face to face in the ring of the duels
    deco.append(npc(RING[0] + side + 0.5, G + 1, RING[1] + 0.5, yaw, name, clan, name.lower(), hat, "katana"))
for z, k in ((-1, "iron"), (2, "golden")):
    deco.append(
        f"summon armor_stand {px + 6.5} {F0 + 3 * PITCH + 1} {pz + z + 0.5 - 0.5} "
        + "{Tags:[mj_deco],Rotation:[90f,0f],Marker:1b,Invulnerable:1b,NoGravity:1b,DisabledSlots:4144959,equipment:{%s}}"
        % ",".join(
            f'{p}:{{id:"minecraft:{k}_{n}",count:1}}'
            for p, n in (("head", "helmet"), ("chest", "chestplate"), ("legs", "leggings"), ("feet", "boots"))
        )
    )
deco += classement.signs(TXT, SC) + quartiers.signs(TXT, SC)
for name, lines in classement.functions(NS).items():
    W(fn / f"classement/{name}.mcfunction", "\n".join(lines) + "\n")
for name, lines in (efface.files(NS) | monstres.functions(NS) | quartiers.functions(NS)).items():
    W(fn / f"{name}.mcfunction", "\n".join(lines) + "\n")
# secrets: a place to step in, counted once per player
SECRETS = {
    "sanctuaire": (px + 2, F0 + 4 * PITCH + 1, pz, "Le petit sanctuaire"),
    "cascade": (FALLS[0] + 5, G + 8, FALLS[1], "La source cachée"),
    "bambous": (GROVE[0], G + 1, GROVE[1], "La clairière aux bambous"),
    "cloche": (BELL[0], G + 5, BELL[1], "La cloche du soir"),
}
for k, (x, y, z, t) in SECRETS.items():
    W(
        pack / f"data/{NS}/advancement/secret/{k}.json",
        J(
            {
                "criteria": {
                    "ici": {
                        "trigger": "minecraft:location",
                        "conditions": {
                            "player": [
                                {
                                    "condition": "minecraft:entity_properties",
                                    "entity": "this",
                                    "predicate": {
                                        "location": {
                                            "dimension": "minecraft:overworld",
                                            "position": {
                                                "x": {"min": x - 2, "max": x + 3},
                                                "y": {"min": y - 1, "max": y + 3},
                                                "z": {"min": z - 2, "max": z + 3},
                                            },
                                        }
                                    },
                                }
                            ]
                        },
                    }
                },
                "rewards": {"function": f"{NS}:secret/{k}"},
            }
        ),
    )
    W(
        fn / f"secret/{k}.mcfunction",
        "\n".join(
            [
                "scoreboard players add @s mj_secret 1",
                "title @s times 5 50 10",
                "title @s subtitle " + SNBT({"text": t, "color": "white"}),
                "title @s title " + SNBT({"text": SC("secret trouvé"), "color": "#ffd166", "bold": True}),
                "tellraw @s "
                + SNBT(
                    [
                        {"text": "✿ ", "color": "#ff9ecf"},
                        {"text": t + " ", "color": "white"},
                        {"score": {"name": "@s", "objective": "mj_secret"}, "color": "#ffd166"},
                        {"text": f" sur {len(SECRETS)}", "color": "gray"},
                    ]
                ),
                "playsound entity.player.levelup master @s ~ ~ ~ 0.7 1.4",
                "execute at @s run particle cherry_leaves ~ ~2 ~ 1 1 1 0 40",
            ]
        )
        + "\n",
    )
for g in DUELS:  # shopkeepers, signs
    if hasattr(DUEL[g["game"]], "decor"):
        tools = SimpleNamespace(npc=npc, text=TXT, spin=SPIN, small=SC)
        SIGNS[g["id"]] += [f"execute in {DIM} run {line}" for line in DUEL[g["game"]].decor(g, tools)]
for g in HANAKO:  # the plates of the rooms: no light of their own, the lamp has to find them
    SIGNS[g["id"]] += [
        f"execute in {DIM} run summon text_display {x} {y} {z} "
        + f"{{Tags:[mj_deco],Rotation:[{yaw}f,0f],background:{0xFF3B2A1E - (1 << 32)},view_range:0.4f,"
        + T % (0.62, 0.62, 0.62)
        + ",text:"
        + SNBT(
            [
                {"text": f" {kanji} ", "color": "#f4e6c8", "bold": True},
                {"text": f"\n {french} ", "color": "#c9b28a", "bold": False},
            ]
        )
        + "}"
        for x, y, z, yaw, kanji, french in g["signs"]
    ]
# They look at who comes near, then turn back
deco.append(
    "execute in minecraft:overworld as @e[type=mannequin,tag=mj_pnj,distance=0..]"
    " store result score @s mj_yaw run data get entity @s Rotation[0]"
)
deco.append(f"function {NS}:classement/affiche")  # the boards and podiums, from what MineControl told
W(
    fn / "deco/retire.mcfunction",  # those of the version before
    f"$execute in {DIM} as @e[tag=mj_deco,$(ou)] at @s run function {NS}:efface\n"
    f"$execute in {DIM} run kill @e[type=armor_stand,$(ou)]\n"
    f"$execute in {DIM} run kill @e[type=item,$(ou)]\n",
)
for g in ALL:
    w = AREA(g)
    where = f"x={g['x'] - w},y=-64,z={-w},dx={2 * w},dy=400,dz={2 * w}"
    lines = [f'function {NS}:deco/retire {{ou:"{where}"}}', *SIGNS[g["id"]]]
    if any("summon mannequin" in line for line in lines):
        lines.append(
            f"execute in {DIM} as @e[type=mannequin,tag=mj_pnj,{where}]"
            " store result score @s mj_yaw run data get entity @s Rotation[0]"
        )
    W(fn / f"deco/{g['id']}.mcfunction", "\n".join(lines) + "\n")
W(
    fn / "pnj/regarde.mcfunction",
    f"execute if entity @a[distance=..6,gamemode=!spectator] run return run function {NS}:pnj/suit\n"
    f"execute if entity @s[tag=mj_tourne] run function {NS}:pnj/repos\n",
)
W(
    fn / "pnj/suit.mcfunction",
    "tag @s add mj_tourne\n"
    "execute facing entity @p[distance=..6,gamemode=!spectator] feet run rotate @s ~ 0\n",
)
W(
    fn / "pnj/repos.mcfunction",
    "tag @s remove mj_tourne\n"
    f"execute store result storage {NS}:pnj a.y int 1 run scoreboard players get @s mj_yaw\n"
    f"function {NS}:pnj/tourne with storage {NS}:pnj a\n",
)
W(fn / "pnj/tourne.mcfunction", "$rotate @s $(y) 0\n")
RULES = {
    "advance_time": "false",
    "advance_weather": "false",
    "spawn_mobs": "false",
    "fall_damage": "false",
    "respawn_radius": "0",
    "block_drops": "false",
    "show_advancement_messages": "false",
    "show_death_messages": "false",
    "random_tick_speed": "0",
    "locator_bar": "false",
    "tnt_explodes": "false",
    "spawn_wandering_traders": "false",
    "spawn_phantoms": "false",
    "fire_spread_radius_around_player": "0",
}
ARENA_RULES = {
    "max_block_modifications": "4000000",  # a sky is laid at once over a large box
    "immediate_respawn": "true",
    "natural_health_regeneration": "false",  # much too fast in a duel: the game gives it back slowly
    "mob_griefing": "false",
    "tnt_explodes": "true",  # to light the TNT of Rush; the game then does the explosion itself, or takes it away
    "limited_crafting": "true",  # no recipe is known but in The Towers: elsewhere metals buy things
}
load = (
    [f"execute in {d} run gamerule {k} {v}" for d in ("minecraft:overworld", DIM) for k, v in RULES.items()]
    + [f"execute in {DIM} run gamerule {k} {v}" for k, v in ARENA_RULES.items()]
    + [f"forceload add {' '.join(map(str, LAND))}"]  # the lobby alone: each arena is loaded while it is drawn
)
load += [
    "time set 13000",
    f"execute in {DIM} run time set 13000",  # each dimension has its own clock
    "weather clear",
    "setworldspawn 0 101 9 180 0",
    "scoreboard players set #etape mj_n 0",
    "scoreboard players set #rate mj_n 0",
    f"schedule function {NS}:pose 100t",
]
W(fn / "construire.mcfunction", "\n".join(load) + "\n")
# One slice every few ticks: the game stops a chain at 65536 commands
for i, (n, d) in enumerate(parts):
    W(fn / f"etape/{i}.mcfunction", f"execute in {d} run function {NS}:{n}\n")
# The next slice is a number, and always the same planned function: a server stopped in the middle of a drawing
# starts it again, and two drawings at once would let the first one unload what the second still has to lay
W(
    fn / "pose.mcfunction",
    f"execute store result storage {NS}:pose a.n int 1 run scoreboard players get #etape mj_n\n"
    "scoreboard players add #etape mj_n 1\n"
    f"execute if score #etape mj_n matches ..{len(parts)} run schedule function {NS}:pose 3t\n"
    f"execute if score #etape mj_n matches {len(parts) + 1}.. run return run function {NS}:fini\n"
    f"function {NS}:etape/suite with storage {NS}:pose a\n",
)
W(fn / "etape/suite.mcfunction", f"$function {NS}:etape/$(n)\n")
for name, best in (("records", "mj_record"), ("puits", "mj_record_puits")):
    W(
        fn / f"oublie_{name}.mcfunction",  # another course: the old times mean nothing
        f"scoreboard players reset * {best}\n"
        + "".join(
            f"scoreboard players reset #{g['id']}_record mj_n\n"
            + records.forget(NS, g["id"])
            + f"scoreboard players set #{g['id']}_oubli mj_n 1\n"  # its board goes when the arena wakes up
            for g in RACES
            if g.get("best", "mj_record") == best
        ),
    )
W(
    fn / "fini.mcfunction",
    f"execute unless score #carte mj_n matches {COURSE}.. run function {NS}:oublie_records\n"
    f"execute unless score #carte mj_n matches {WELLS_MAP}.. run function {NS}:oublie_puits\n"
    + "".join(f"scoreboard players set #{g['id']}_dessin mj_n 1\n" for g in VAST)
    + f"scoreboard players set #carte mj_n {MAP}\nfunction {NS}:deco\nfunction {NS}:charge\n"
    f"execute if score #rate mj_n matches 1 run schedule clear {NS}:construire\n"  # not now: at the next start
    "execute if score #rate mj_n matches 1 run return run"
    " say MINIJEUX: il manque un morceau de carte, tout sera redessiné au prochain démarrage\n"
    "say MINIJEUX: carte construite\n",
)
# Our own model: a red bed nobody else sees in the hand, which would give an invisible player away
BED = 'paper[item_model="minijeux:lit",custom_name={text:"Quitter la partie",color:"red",italic:false},lore=[{text:"Clic droit, puis garde-le en main 3 secondes",color:"gray",italic:false}],custom_data={mj:"quitter"},max_stack_size=1,consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}]'
tick = [
    "# Hub: bring back who falls, turn the icons, open the game window",
    f"execute in minecraft:overworld as @a[x=-150,y=-64,z=-150,dx=300,dy=140,dz=300] run tp @s {SPAWN} 180 0",
    *(
        f"execute if score #t mj_n matches {k} in minecraft:overworld if entity @a[distance=0..]"
        f" as @e[type=item_display,tag=mj_tourne_hub] at @s run tp @s ~ ~ ~ ~{3 * TURN} ~"
        for k in range(2, 20, TURN)
    ),
]
# What only runs for the arenas that are awake (veille.py): #<id>_veille
arena_tick = {g["id"]: [] for g in ALL}
# The game tells who clicks on a character: reading them all in each tick was two thirds of the work at rest
W(
    pack / f"data/{NS}/advancement/porte.json",
    J(
        {
            "criteria": {
                way: {
                    "trigger": f"minecraft:{trigger}",
                    "conditions": {
                        "player": {"location": {"dimension": "minecraft:overworld"}},
                        "entity": {"type": "minecraft:interaction"},
                    },
                }
                for way, trigger in (
                    ("droit", "player_interacted_with_entity"),
                    ("gauche", "player_hurt_entity"),
                )
            },
            "requirements": [["droit", "gauche"]],
            "rewards": {"function": f"{NS}:accueil/clic"},
        }
    ),
)
clicks = {"interaction": ("target", []), "attack": ("attacker", [])}
W(
    fn / "accueil/clic.mcfunction",
    f"advancement revoke @s only {NS}:porte\n"
    + "".join(
        f"execute at @s as @e[type=interaction,distance=..12] if data entity @s {way}"
        f" run function {NS}:accueil/clic_{way}\n"
        for way in clicks
    ),
)
for g in GAMES:
    go = (
        f"at @s run function {NS}:salon/{g['id']}/fenetre"
        if g in DUELS
        else f"at @s run function {NS}:carte/{g['id']}/fenetre"
        if g in MAPPED
        else f'run function {NS}:veille/vitrine {{i:"{g["id"]}"}}'
    )
    for who, lines in clicks.values():
        lines.append(f"execute if entity @s[tag=mj_{g['id']}] on {who} {go}")
for way, (_, lines) in clicks.items():  # as the character
    W(fn / f"accueil/clic_{way}.mcfunction", "\n".join([*lines, f"data remove entity @s {way}"]) + "\n")
W(fn / "menu.mcfunction", "$zmenu open $(menu) @s false\n")
tnt = next(g for g in GAMES if g["game"] == "decay")
X, H2 = tnt["x"], tnt["half"]
BOX = f"x={X - H2 - 1},y=77,z={-H2 - 1},dx={2 * H2 + 2},dy=40,dz={2 * H2 + 2}"
arena_tick[tnt["id"]] += [
    "# TNT Run: the block under the feet lights up, then goes",
    f"execute in {DIM} as @a[{BOX},gamemode=survival] at @s run function {NS}:tnt/joueur",
    "scoreboard players reset @a[gamemode=!survival] mj_depart",
    "execute as @e[type=marker,tag=mj_tnt] at @s run function minijeux:tnt/bloc",
]
# Spleef: a horn that looks like a shovel, so that a right click throws a snowball. It is no tool: digging
# with it does not count as a use, only a click does (mj_tir).
SNOW = 0.05  # seconds a throw takes: a tick, so that one throws as fast as one clicks
arena_tick["spleef"] += [
    f"execute if score #spleef_p mj_n matches 2 as @a[tag=mj_vivant_spleef,scores={{mj_tir=1..}}] at @s run function {NS}:spleef/lance",
    # The plugin only looks at eggs: ours has the picture of a snowball, and no chick may come out
    f"execute if score #spleef_p mj_n matches 2 in {DIM} positioned -300 100 0 run kill @e[type=chicken,distance=..60]",
]
W(
    fn / "spleef/pelle.mcfunction",
    "scoreboard players set @s mj_tir 0\n"
    'give @s goat_horn[item_model="minecraft:diamond_shovel",custom_name={text:"Pelle à neige",color:"aqua",italic:false},'
    'lore=[{text:"Clic gauche : casser la neige",color:"gray",italic:false},{text:"Clic droit : lancer une boule de neige",color:"gray",italic:false}],'
    'custom_data={mj:"pelle"},max_stack_size=1,'
    'attribute_modifiers=[{type:"minecraft:block_break_speed",id:"minijeux:pelle",amount:110,operation:"add_value",slot:"mainhand"}],'
    f'instrument={{sound_event:"minecraft:intentionally_empty",use_duration:{SNOW}f,range:1f,description:""}},'
    "tooltip_display={hidden_components:[instrument,attribute_modifiers]},"
    "use_effects={can_sprint:true,speed_multiplier:1f,interact_vibrations:false}]\n",
)
W(
    fn / "spleef/lance.mcfunction",
    "scoreboard players set @s mj_tir 0\n"
    'execute anchored eyes positioned ^ ^ ^ run summon egg ~ ~ ~ {Tags:[mj_neige],Item:{id:"minecraft:snowball",count:1}}\n'
    "data modify entity @e[type=egg,tag=mj_neige,limit=1] Owner set from entity @s UUID\n"
    f"execute anchored eyes positioned ^ ^ ^1.5 summon marker run function {NS}:spleef/vise\n"
    "tag @e[type=egg,tag=mj_neige] remove mj_neige\n"
    "playsound entity.egg.throw master @a[tag=mj_spleef] ~ ~ ~ 0.6 1\n",
)
BALL = "entity @e[type=egg,tag=mj_neige,limit=1]"
W(
    fn / "spleef/vise.mcfunction",  # as a point 1.5 blocks ahead: a tick of flight, like a real one
    "".join(
        f"execute store result score #a mj_n run data get entity @s Pos[{k}] 1000\n"
        f"execute store result score #b mj_n run data get {BALL} Pos[{k}] 1000\n"
        "scoreboard players operation #a mj_n -= #b mj_n\n"
        f"execute store result {BALL} Motion[{k}] double 0.001 run scoreboard players get #a mj_n\n"
        for k in range(3)
    )
    + "kill @s\n",
)
say = lambda t, c, p: [
    "title @s times 0 25 5",
    'title @s subtitle ""',
    f'title @s title {{text:"{t}",color:"{c}",bold:true}}',
    f"playsound block.note_block.pling master @s ~ ~ ~ 1 {p}",
]
L = ["scoreboard players add @s mj_depart 1"]
for n, (t, c, p) in {
    1: ("3", "red", "0.8"),
    20: ("2", "gold", "0.8"),
    40: ("1", "yellow", "0.8"),
    60: ("COURS !", "green", "1.6"),
}.items():
    L += [f"execute if score @s mj_depart matches {n} run {x}" for x in say(t, c, p)]
L += [f"execute if score @s mj_depart matches 60.. positioned ~ ~-0.3 ~ run function {NS}:tnt/sol"]
W(fn / "tnt/joueur.mcfunction", "\n".join(L) + "\n")
near = [(0, 0), (0.3, 0), (-0.3, 0), (0, 0.3), (0, -0.3), (0.3, 0.3), (0.3, -0.3), (-0.3, 0.3), (-0.3, -0.3)]
p = lambda a, b: f"~{a or ''} ~ ~{b or ''}"
W(
    fn / "tnt/sol.mcfunction",
    "# The block under the middle of the player; at an edge, the one holding them\n"
    + "\n".join(
        [
            f"execute positioned {p(a, b)} unless block ~ ~ ~ air run return run function {NS}:tnt/touche"
            for a, b in near
        ]
    )
    + "\n",
)
W(
    fn / "tnt/touche.mcfunction",
    f"execute if block ~ ~ ~ tnt align xyz positioned ~.5 ~.5 ~.5 run function {NS}:tnt/allume\n",
)
W(
    fn / "tnt/allume.mcfunction",
    "setblock ~ ~ ~ shroomlight\nsummon marker ~ ~ ~ {Tags:[mj_tnt]}\nplaysound block.note_block.hat block @a[distance=..12] ~ ~ ~ 0.4 1.6\n",
)
W(
    fn / "tnt/bloc.mcfunction",
    "scoreboard players add @s mj_depart 1\nexecute if score @s mj_depart matches 7.. if block ~ ~ ~ shroomlight run particle flame ~ ~ ~ 0.3 0.3 0.3 0.02 6\nexecute if score @s mj_depart matches 7.. if block ~ ~ ~ shroomlight run setblock ~ ~ ~ air\nexecute if score @s mj_depart matches 7.. run kill @s\n",
)
tick += ["# Arenas: a way out in the last slot, and respawn on the balcony"]
tick += [
    # in a duel it can be moved, or thrown away: an inventory is short there
    f"execute in {DIM} as @a[distance=0..,tag=!mj_pv] unless items entity @s hotbar.8 {OUT} run item replace entity @s hotbar.8 with {BED}"
]
tick += [
    "# Spectators stay around their arena: the game itself can take them to the lobby, through a player's eyes",
    f"execute in minecraft:overworld as @a[distance=0..,{WATCH}] in {DIM} run function {NS}:spectre/rappel",
    # the plugin of the lobby takes back an operator's right to fly a tick after they left: they would fall
    f"execute in {DIM} as @a[distance=0..,{WATCH}] unless predicate {NS}:vole run function {NS}:spectre/vole",
    f"execute in {DIM} as @a[distance=0..,{WATCHING}] at @s run function {NS}:spectre/tick",
]
# « mj_hub » marks who is in no arena: one tag to read, whatever the number of the arenas
ZONE = lambda g: f"@s[x={g['x'] - AREA(g)},y=-64,z={-AREA(g)},dx={2 * AREA(g)},dy=380,dz={2 * AREA(g)}]"
tick += [
    f"execute in minecraft:overworld as @a[distance=0..,tag=!mj_hub] run function {NS}:sort",
    f"execute in {DIM} as @a[distance=0..,tag=mj_hub] run function {NS}:arene/arrivee",
]
W(fn / "arene/aucune.mcfunction", "".join(f"tag @s remove mj_{g['id']}\n" for g in ALL))
W(
    fn / "arene/arrivee.mcfunction",
    "".join(f"execute if entity {ZONE(g)} run return run function {NS}:entre/{g['id']}\n" for g in ALL),
)
for g in ALL:
    arena_tick[g["id"]].append(  # straight from an arena to another: taken in at the next tick
        f"execute in {DIM} as @a[distance=0..,tag=mj_{g['id']},tag=!mj_hub] unless entity {ZONE(g)}"
        " run tag @s add mj_hub"
    )
    W(
        fn / f"entre/{g['id']}.mcfunction",
        "\n".join(
            [f"execute if entity @s[tag=mj_{g['id']}] run return run tag @s remove mj_hub"]
            + ["scoreboard players set @s mj_sol 5"]
            + [f"function {NS}:arene/aucune", "tag @s remove mj_hub"]
            + ["scoreboard players reset @s mj_va", "scoreboard players reset @s mj_va_t"]
            + [veille.wake(NS, g["id"])]  # who came by the command of the arena
            + [f"tag @s add mj_{g['id']}", "spawnpoint @s {} {} {} {} {}".format(*g["wait"], *LOOK_FROM(g))]
        )
        + "\n",
    )
W(
    fn
    / "arene/panne.mcfunction",  # back after a crash: what the plugin of the arenas does when somebody leaves
    "scoreboard players set @s mj_lieu 0\nattribute @s attack_damage base set 1\n"
    + "".join(f"tag @s remove mj_vivant_{g['id']}\n" for g in ALL),
)
W(
    fn / "sort.mcfunction",
    "\n".join(
        [f"execute if entity @s[tag=mj_{g['id']}] run function {NS}:{g['id']}/sort" for g in LATE_JOIN + AIR]
        + [f"function {NS}:arene/aucune", "tag @s add mj_hub"]
        + [f"execute unless score @s mj_lieu matches 0.. run function {NS}:arene/panne"]
        + ["tag @s remove mj_arrive", "execute if entity @s[team=mj_course] run team leave @s"]
        + ["spawnpoint @s 0 101 9 180 0", f"clear @s {OUT}", "scoreboard players reset @s mj_retour"]
    )
    + "\n",
)
tick += [
    "# Going back to the hub",
    f"execute as @a[scores={{mj_retour=1..}}] at @s run function {NS}:retour/tick",
]
tick += [
    "# Bars and player counts, once a second",
    "scoreboard players add #t mj_n 1",
    f"execute if score #t mj_n matches 20.. run function {NS}:seconde",
    *(
        f"execute if score #t mj_n matches {k} in minecraft:overworld if entity @a[distance=0..]"
        f" as @e[type=mannequin,tag=mj_pnj] at @s run function {NS}:pnj/regarde"
        for k in (1, 5, 9, 13, 17)
    ),
    "# The arenas that are awake",
    f"execute if score #eveillees mj_n matches 1.. run function {NS}:arene/tic",
]
charge = [
    "scoreboard objectives add mj_depart dummy",
    "scoreboard objectives add mj_secret dummy",
    "scoreboard objectives add mj_sol dummy",
    "scoreboard objectives add mj_clic dummy",
    "scoreboard objectives add mj_retour dummy",
    "scoreboard objectives add mj_tenu dummy",
    "scoreboard objectives add mj_n dummy",
    "scoreboard objectives add mj_rang dummy",
    "scoreboard objectives add mj_yaw dummy",
    "scoreboard objectives add mj_lieu dummy",
    "execute unless entity @a run scoreboard players reset * mj_lieu",  # who was in an arena when the server died
    "scoreboard objectives add mj_tab dummy",
    "scoreboard objectives setdisplay list mj_tab",
    # Operators would read every order MineControl gives; the console still shows them
    *(f"execute in {d} run gamerule send_command_feedback false" for d in ("minecraft:overworld", DIM)),
]
# Races (jump.py): a gate that opens, stages, falls back to the last stage, a clock and records.
# The arena only knows who is in; it ends when the last player has left.
LAST, SHARE = 1200, 30  # ticks left to the others once this percentage of the players is at the top
CLOCK = f"{NS}:course"
clock = lambda path="txt", col="#ffd65c": {"storage": CLOCK, "nbt": path, "interpret": True, "color": col}


MISS = "scoreboard players add @s mj_pr_faute 1"  # for the achievements (profil.py)


def race(g):
    i, checks, best = g["id"], g["checks"], g.get("best", "mj_record")
    words = g.get("words") or dict(
        go="GRIMPE !",
        hurry="vite, jusqu'au sommet",
        minute="Plus qu'une minute pour atteindre le sommet !",
        stage="étape",
        done="au sommet !",
    )
    racers = f"@a[tag=mj_vivant_{i},tag=!mj_arrive]"
    gate = "execute in {} run fill {} {} {} {} {} {} %s".format(DIM, *g["shutter"])
    F = lambda name, *lines: W(fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    zero = [f"scoreboard players set #{i}_{k} mj_n 0" for k in "taf"]
    walls, led = [gate], LED.get(i)
    if "behind" in g:  # closed behind as well: nobody goes round the other way during the countdown
        walls.append("execute in {} run fill {} {} {} {} {} {} %s".format(DIM, *g["behind"]))
    closed = [w % "pink_stained_glass" for w in walls]
    left = [bateaux.cleared(g, DIM)] if g in BOATS else []
    F("pret", *zero, *closed, *left, f"schedule clear {NS}:{i}/sortie")
    F(
        "depart",
        *zero,
        *closed,
        f"tag @a[tag=mj_vivant_{i}] remove mj_arrive",
        f"scoreboard players set @a[tag=mj_vivant_{i}] mj_etape 0",
        f"team join mj_course @a[tag=mj_vivant_{i}]",
        *(led.ready(g) if led else []),
    )
    L = [f"scoreboard players add #{i}_t mj_n 1"]
    for n, (t, col, pitch) in {
        1: ("3", "red", "0.8"),
        20: ("2", "gold", "0.8"),
        40: ("1", "yellow", "0.8"),
        60: (words["go"], "green", "1.6"),
    }.items():
        L += [
            f"execute if score #{i}_t mj_n matches {n} as {racers} at @s run {x}" for x in say(t, col, pitch)
        ]
    F(
        "course",
        *L,
        *(f"execute if score #{i}_t mj_n matches 60 run " + w % "air" for w in walls),
        *(led.tick(g) if led else [f"execute as {racers} at @s run function {NS}:{i}/joueur"]),
        f"execute if score #{i}_t mj_n matches 80.. unless entity {racers} run return run function {NS}:{i}/termine",
        f"execute if score #{i}_f mj_n matches 1.. run return run function {NS}:{i}/compte",
        f"execute if score #{i}_a mj_n matches 1.. run function {NS}:{i}/part",
        # the arena stops by itself after some minutes: the last one is announced as well
        f"execute if score #{i}_f mj_n matches 0 if score #{i}_t mj_n matches {1200 * g['minutes'] - LAST - 40}.."
        f" run function {NS}:{i}/derniere",
    )
    F(
        "part",  # share of the players in the race, those who left aside, who are at the top
        f"execute store result score #n mj_n if entity {racers}",
        f"scoreboard players operation #n mj_n += #{i}_a mj_n",
        f"scoreboard players operation #u mj_n = #{i}_a mj_n",
        "scoreboard players operation #u mj_n *= #100 mj_n",
        "scoreboard players operation #u mj_n /= #n mj_n",
        f"execute if score #u mj_n matches {SHARE}.. run function {NS}:{i}/derniere",
    )
    F(
        "derniere",
        f"scoreboard players set #{i}_f mj_n {LAST}",
        f"title {racers} times 5 50 10",
        f"title {racers} subtitle " + SNBT({"text": words["hurry"], "color": "white"}),
        f"title {racers} title " + SNBT({"text": SC("dernière minute !"), "color": "#ffd65c", "bold": True}),
        f"tellraw @a[tag=mj_{i}] "
        + SNBT(
            [
                "",
                {"text": "⛩ ", "color": "#ff9ecf"},
                {"text": words["minute"], "color": "#ffd65c"},
            ]
        ),
        f"execute as @a[tag=mj_{i}] at @s run playsound block.bell.use master @s ~ ~ ~ 0.8 1.2",
    )
    F(
        "compte",
        f"scoreboard players remove #{i}_f mj_n 1",
        *[  # no title: they are in the middle of a jump
            f"execute if score #{i}_f mj_n matches {20 * k} as {racers} at @s"
            f" run playsound block.note_block.hat master @s ~ ~ ~ 1 {1.8 if k < 4 else 1.2}"
            for k in (30, 10, 5, 4, 3, 2, 1)
        ],
        f"execute if score #{i}_f mj_n matches ..0 run function {NS}:{i}/termine",
    )
    F(
        "perdu",  # once, for who is still climbing at the end: nothing catches those who fall any more
        "scoreboard players reset @s mj_etape",
        f"tp @s {BALCONY(g)}",
        "title @s times 5 50 15",
        "title @s subtitle " + SNBT({"text": "le temps est écoulé", "color": "white"}),
        "title @s title " + SNBT({"text": SC("perdu !"), "color": "#ff7a7a", "bold": True}),
        "execute at @s run playsound block.note_block.bass master @s ~ ~ ~ 1 0.7",
    )
    last = len(checks) - 1
    at = lambda k: f"execute if score @s mj_etape matches {k} if entity"
    landed = 'predicate {condition:"entity_properties",entity:"this",predicate:{flags:{is_on_ground:true}}}'
    if led:
        led.rules(g, F, dim=DIM, SC=SC, SNBT=SNBT, bar=bar, clock=clock, miss=MISS)
    elif g in WELLS:  # in the water: the next well; on anything else, once below the edge: again
        touch = "scoreboard players set #eau mj_n"
        player = [
            f"{touch} 0",
            f"execute if block ~ ~ ~ water run {touch} 1",
            # on the edge with a foot in the water: it counts
            *[
                f"execute if {landed} if block ~{a} ~-.5 ~{b} water run {touch} 1"
                for a in (0.3, -0.3)
                for b in (0.3, -0.3)
            ],
        ]
        player += [
            f"execute if score @s mj_etape matches {k} if score #eau mj_n matches 1 run return run function {NS}:{i}/"
            + ("arrivee" if k == last else f"suite_{k + 1}")
            for k in range(last + 1)
        ] + [
            f"{at(k)} @s[y=-64,dy={low + 63}] if {landed} run return run function {NS}:{i}/rate_{k}"
            for k, (*_, low) in enumerate(checks)
        ]
    else:
        player = [
            f"{at(k)} @s[y=-64,dy={low + 63}] run return run function {NS}:{i}/retour_{k}"
            for k, (*_, low) in enumerate(checks)
        ]
    for k, (a, b, c, yaw, _) in enumerate([] if led else checks):
        F(
            f"retour_{k}",
            f"tp @s {a + 0.5} {b} {c + 0.5} {yaw} 0",
            "execute at @s run playsound entity.player.splash master @s ~ ~ ~ 0.4 1.5",
            *([] if g in WELLS else [MISS]),
        )
        if g in WELLS:  # without a word, the same well again looks like a bug
            F(
                f"rate_{k}",
                f"tp @s {a + 0.5} {b} {c + 0.5} {yaw} 0",
                "title @s times 0 22 6",
                "title @s subtitle "
                + SNBT({"text": f"tu recommences le puits {k + 1} sur {last + 1}", "color": "white"}),
                "title @s title " + SNBT({"text": SC("raté !"), "color": "#ff7a7a", "bold": True}),
                "execute at @s run playsound block.note_block.bass master @s ~ ~ ~ 1 0.7",
                MISS,
            )
        if k and g in WELLS:
            F(
                f"suite_{k}",
                f"function {NS}:{i}/retour_{k}",
                "title @s times 3 30 8",
                "title @s subtitle " + SNBT({"text": g["names"][k], "color": "white"}),
                "title @s title "
                + SNBT({"text": SC(f"puits {k + 1} sur {last + 1}"), "color": g["hexa"], "bold": True}),
                f"execute at @s run function {NS}:{i}/etape_{k}",
            )
        elif k:
            # the whole landing, rim included: the body (0.6 wide) only has to touch the zone, which
            # starts at the height of the head of who sneaks, so not of who falls past it
            x, z, dx, dz = g["landings"][k]
            player.append(
                f"{at(k - 1)} @s[x={x + 0.3:.1f},y={b + 1.4:.1f},z={z + 0.3:.1f},dx={dx - 0.6:.1f},dy=0,dz={dz - 0.6:.1f}]"
                f" run return run function {NS}:{i}/etape_{k}"
            )
        if k:
            F(
                f"etape_{k}",
                f"scoreboard players set @s mj_etape {k}",
                f"function {NS}:{i}/temps",
                bar(
                    {"text": "⛩ ", "color": "#ff9ecf"},
                    {
                        "text": SC(words["stage"])
                        + (f" {k + 1} " if g in WELLS else f" {k} ")
                        + SC("sur")
                        + (f" {last + 1}" if g in WELLS else f" {last}"),
                        "color": "white",
                    },
                    {"text": "   ", "color": "gray"},
                    clock(),
                ),
                "playsound block.note_block.bell master @s ~ ~ ~ 1 1.4",
                "particle cherry_leaves ~ ~2 ~ 1 1 1 0 25",
            )
    if g not in WELLS and not led:
        x, y, z, r = g["finish"]
        player.append(  # standing anywhere on the summit
            f"execute if score @s mj_etape matches {last} positioned {x + 0.5} {y} {z + 0.5} if entity @s[distance=..{r}]"
            f" at @s unless entity @s[y=-64,dy={y + 63}] if {landed} run function {NS}:{i}/arrivee"
        )
    if not led:
        F("joueur", *player)
    F(
        "temps",  # ticks since the gate opened, as 1:03.25
        f"scoreboard players operation #u mj_n = #{i}_t mj_n",
        "scoreboard players remove #u mj_n 60",
        "scoreboard players operation #m mj_n = #u mj_n",
        "scoreboard players operation #m mj_n /= #1200 mj_n",
        "scoreboard players operation #s mj_n = #u mj_n",
        "scoreboard players operation #s mj_n /= #20 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        "scoreboard players operation #c mj_n = #u mj_n",
        "scoreboard players operation #c mj_n %= #20 mj_n",
        "scoreboard players operation #c mj_n *= #5 mj_n",
        f'data modify storage {CLOCK} a set value {{y:"",z:""}}',
        *[
            f"execute store result storage {CLOCK} a.{k} int 1 run scoreboard players get #{k} mj_n"
            for k in "msc"
        ],
        f'execute if score #s mj_n matches ..9 run data modify storage {CLOCK} a.y set value "0"',
        f'execute if score #c mj_n matches ..9 run data modify storage {CLOCK} a.z set value "0"',
        f"function {NS}:{i}/ecrit with storage {CLOCK} a",
    )
    F("ecrit", f'$data modify storage {CLOCK} txt set value "$(m):$(y)$(s).$(z)$(c)"')
    who = {"selector": "@s", "color": "white"}
    place = [
        {"score": {"name": "@s", "objective": "mj_place"}, "color": "#ffd65c", "bold": True},
        clock("rang"),
    ]
    F(
        "arrivee",
        "tag @s add mj_arrive",
        f"scoreboard players add #{i}_a mj_n 1",
        f"function {NS}:{i}/temps",
        # the same time as the one before: the same place
        f"execute if score #{i}_a mj_n matches 1 run scoreboard players set #{i}_du mj_n -1",
        f"execute unless score #{i}_du mj_n = #u mj_n run scoreboard players operation #{i}_ex mj_n = #{i}_a mj_n",
        f"scoreboard players operation #{i}_du mj_n = #u mj_n",
        f"scoreboard players operation @s mj_place = #{i}_ex mj_n",
        "scoreboard players operation @s mj_temps = #u mj_n",
        f'data modify storage {CLOCK} rang set value "e"',
        f'execute if score @s mj_place matches 1 run data modify storage {CLOCK} rang set value "er"',
        "title @s times 5 60 15",
        "title @s subtitle " + SNBT(["", *place, {"text": "  •  ", "color": "gray"}, clock()]),
        "title @s title " + SNBT({"text": SC(words["done"]), "color": g["hexa"], "bold": True}),
        f"tellraw @a[tag=mj_{i}] "
        + SNBT(
            ["", {"text": "⛩ ", "color": "#ff9ecf"}, who, {"text": " arrive ", "color": "gray"}, *place]
            + [{"text": " en ", "color": "gray"}, clock()]
        ),
        "playsound ui.toast.challenge_complete master @s ~ ~ ~ 0.7 1.2",
        "particle cherry_leaves ~ ~3 ~ 2 1 2 0 80",
        "particle end_rod ~ ~1 ~ 0.5 1 0.5 0.1 40",
        # unless: also true for whoever has no time yet
        f"execute unless score @s {best} <= @s mj_temps run function {NS}:{i}/perso",
        f"execute unless score #{i}_record mj_n <= @s mj_temps run function {NS}:{i}/record",
        # nothing to do at the bottom of a well: they watch the others
        *([f"function {NS}:{i}/regarde"] if g in WELLS + BOATS + AIR else []),
    )
    if g in WELLS + BOATS + AIR:
        F(
            "regarde",
            "gamemode spectator @s",
            *([f"function {NS}:{i}/range"] if g in AIR else []),
            "scoreboard players set @s mj_tenu 0",
            f"execute if entity @s[tag=!mj_arrive] run tp @s {checks[0][0] + 0.5} {checks[0][1] + 2} {checks[0][2] + 0.5} 180 40",
            f"function {NS}:spectre/aide",
        )
    F(
        "perso",
        f"scoreboard players operation @s {best} = @s mj_temps",
        "tellraw @s " + SNBT({"text": "  Ton meilleur temps !", "color": g["hexa"]}),
    )
    F(
        "record",
        f"scoreboard players operation #{i}_record mj_n = @s mj_temps",
        f"data modify storage {CLOCK} {i} set from storage {CLOCK} txt",
        f'function {NS}:records/note {{jeu:"{i}"}}',
        f"tellraw @a[tag=mj_{i}] " + SNBT({"text": "  Nouveau record du serveur !", "color": "#ffd65c"}),
        "tag @s add mj_champion",
        # and in the lobby; who just came has no place yet
        f"execute as @a[tag=!mj_{i}] unless score @s mj_lieu matches 1.. run tellraw @s "
        + SNBT(
            [
                "",
                {"text": "⛩ ", "color": "#ff9ecf"},
                {"selector": "@a[tag=mj_champion,limit=1]", "color": "white"},
                {"text": " bat le record du serveur : ", "color": "gray"},
                {"text": f"{g['name']}, {g['map']} ", "color": g["hexa"]},
                clock(i),
            ]
        ),
        f"data modify entity @e[type=text_display,tag=mj_record_{i},limit=1] text set value "
        + SNBT(
            [RECORD, {"selector": "@a[tag=mj_champion,limit=1]", "color": "white"}, {"text": "  "}, clock(i)]
        ),
        "tag @s remove mj_champion",
    )
    F(
        "termine",
        f"function {NS}:phase/{i}_3",
        *left,
        f"tellraw @a[tag=mj_{i}] "
        + SNBT({"text": "Course finie, retour au hub dans 8 secondes.", "color": "gray"}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as @a[tag=mj_{i},tag=mj_vivant_{i}] at @s run {leave}")
    return [f"execute if score #{i}_p mj_n matches 2 run function {NS}:{i}/course"]


def race_clock(i):
    """During a race, the bar counts the time up, then the last minute down, and those who arrived."""
    L = [
        f"scoreboard players operation #{i}_vie mj_n = #{i}_a mj_n",
        f"scoreboard players operation #s mj_n = #{i}_t mj_n",
        "scoreboard players remove #s mj_n 60",
        "execute if score #s mj_n matches ..0 run scoreboard players set #s mj_n 0",
        f"execute if score #{i}_f mj_n matches 1.. run scoreboard players operation #s mj_n = #{i}_f mj_n",
        f"execute if score #{i}_f mj_n matches 1.. run scoreboard players add #s mj_n 19",  # rounded up
        "scoreboard players operation #s mj_n /= #20 mj_n",
        "scoreboard players operation #m mj_n = #s mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        f"effect give @a[tag=mj_vivant_{i}] saturation 2 0 true",  # hungry players cannot sprint
    ]
    W(fn / f"{i}/horloge.mcfunction", "\n".join(L) + "\n")
    return [f"execute if score #{i}_p mj_n matches 2 run function {NS}:{i}/horloge"]


voltige.shared(
    SimpleNamespace(data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content))),
    lambda name, *lines: W(fn / f"elytre/{name}.mcfunction", "\n".join(lines) + "\n"),
)
bateaux.shared(lambda name, *lines: W(fn / f"bateau/{name}.mcfunction", "\n".join(lines) + "\n"), DIM)
for g in RACES:
    arena_tick[g["id"]] += race(g)
charge += [
    *(f"scoreboard objectives add {k} dummy" for k in ("mj_etape", "mj_place", "mj_temps", "mj_record")),
    *(f"scoreboard objectives add {g['best']} dummy" for g in RACES if "best" in g),
    *(line for g in BOATS + AIR for line in LED[g["id"]].load(g)),
    *(f"scoreboard players set #{n} mj_n {n}" for n in (2, 3, 4, 5, 20, 50, 100, 160, 1000, 1200)),
    "team add mj_course",
    "team modify mj_course collisionRule never",  # nobody pushes anybody off
]
own_sec = {}
WINDOWS = {}  # those a duel draws itself: a function that takes the way to write a title
RULES_OF = {"hide": hide_rules, "murder": murder_rules, "loup": loup_rules, "build": build_rules}
RULES_OF |= {
    "dac": dac_rules,
    "hanako": hanako_rules,
    "kamikakushi": kami_rules,
    "party": bal.rules,
    "gun": armes.rules,
    "pictionary": pictionary.rules,
    "telephone": telephone.rules,
    "imposteur": imposteur.rules,
} | {k: m.rules for k, m in DUEL.items()}


def laid(name):
    """The file of a structure that the rules lay during a game."""
    file = pack / f"data/{NS}/structure/{name}.nbt"
    file.parent.mkdir(parents=True, exist_ok=True)
    return file


for g in LATE_JOIN:
    lines = RULES_OF[g["game"]](
        g,
        SimpleNamespace(
            W=W,
            MAP=MAP,
            fn=fn,
            data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content)),
            structure=laid,
            NS=NS,
            SC=SC,
            SNBT=SNBT,
            FULL=FULL,
            bar=bar,
            leave=leave,
            number=NUMBER[g["id"]],
            map=ARENAS[g["id"]],
            commands=commands,
            relative=relative,
            exit=BED,
        ),
    )
    arena_tick[g["id"]] += lines["tick"]
    own_sec[g["id"]] = lines["second"]
    WINDOWS[g["id"]] = lines.get("windows")
    charge += lines["load"]
# The canvases of the drawing games, and what their players type. After the rules, which read the button first.
tools = SimpleNamespace(
    W=W, fn=fn, data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content)), NS=NS, SNBT=SNBT
)
lines = toile.write(tools, {pictionary.CANVAS: PICTO[0]["canvas"][0]} | telephone.canvases(PHONE[0]))
tick += ["# Canvases", *lines["tick"]]
charge += lines["load"]
charge += toile.spoken(
    tools, [("mj_pi_joue", f"{NS}:pictionary/devine"), ("mj_te_joue", f"{NS}:telephone/dicte")]
)
charge += sculpture.LOAD
# What the duels share. Their maps never use a block that players place: they could be broken with it.
drawn = {b.split("[")[0] for g in DUELS for b in ARENAS[g["id"]].values()}
assert not drawn & set(duels.PLACED), sorted(drawn & set(duels.PLACED))
tools = SimpleNamespace(
    W=W, fn=fn, data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content)), NS=NS, SNBT=SNBT
)
# the balls of fire of the Gun Game spare its map too; what players place elsewhere must still break
spared = {b.split("[")[0] for g in GUN for b in ARENAS[g["id"]].values()}
assert not spared & set(duels.PLACED), sorted(spared & set(duels.PLACED))
lines = duels.shared(tools, drawn | spared)
towers.shared(tools)
metal.shared(tools)
tick += ["# Duels", *lines["tick"]]
W(
    fn / "arene/tic.mcfunction",
    "\n".join(
        ["execute as @e[type=item_display,tag=mj_spin] at @s run tp @s ~ ~ ~ ~3 ~"]
        + [
            f"execute if score #{i}_veille mj_n matches 1.. run function {NS}:arene/{i}_tic"
            for i in arena_tick
        ]
        # The creatures of the horror games walk by themselves when a game moves them (sculpture.py)
        + [f"execute as @e[type=item_display,tag=mj_mo] at @s run function {NS}:modele/tic"]
    )
    + "\n",
)
for k, (i, own) in enumerate(arena_tick.items(), 1):  # each second, but not all in the same tick
    own.insert(0, f"execute if score #t mj_n matches {k % 20} run function {NS}:arene/{i}_sec")
    W(fn / f"arene/{i}_tic.mcfunction", "\n".join(own) + "\n")
duel_sec = [
    *lines["second"],
    f"execute in {DIM} as @e[type=item,distance=0..] if items entity @s contents {OUT} run kill @s",
]
charge += lines["load"]
# The evening, led from MineControl: send everyone to a game, call everyone back, places of a game.
LOBBY = "tag=mj_hub"  # who is in no arena
shout = lambda who, small, big, col: [
    f"title {who} times 5 45 10",
    f"title {who} subtitle " + SNBT({"text": big, "color": col, "bold": True}),
    f"title {who} title " + SNBT({"text": SC(small), "color": "white"}),
    f"execute as {who} at @s run playsound block.note_block.chime master @s ~ ~ ~ 1 1.2",
]


def placed(g):
    """The tag of a player to whom our own rules gave a place; None: the arena knows who won."""
    if g not in OWN:
        return None
    if g in RACES:
        return "mj_arrive"
    return {
        "dac": "mj_dc_classe",
        "party": "mj_bp_classe",
        "pictionary": "mj_pi_classe",
        "telephone": "mj_te_classe",
        "imposteur": "mj_im_classe",
        "hanako": "mj_hn_classe",
        "kamikakushi": "mj_km_classe",
        "hide": f"{hide_mark(g)}_classe",
        "murder": "mj_mu_classe",
        "loup": "mj_lg_classe",
        "build": "mj_bb_classe",
    }.get(g["game"], "mj_pv_classe")


for g in ALL:
    i = g["id"]
    alive = f"@a[tag=mj_vivant_{i}]"
    count = profil.counted(NS, i)
    W(
        fn / f"soiree/fin_{i}.mcfunction",  # out of the game: as many players were left, winner included
        "$scoreboard players set $(nom) mj_rang 0\n"
        f"execute store result score #reste mj_n if entity {alive}\n"
        f"scoreboard players operation #reste mj_n += #{i}_g mj_n\n"
        f"$execute if score #{i}_x mj_n matches 0 if entity @a[name=$(nom),tag=mj_vivant_{i}]"
        " run scoreboard players operation $(nom) mj_rang = #reste mj_n\n"
        f"{count}"
        f"$tag @a[name=$(nom)] remove mj_vivant_{i}\n",
    )
    if g in OWN:  # the place we gave; 101: none
        who = f"@a[name=$(nom),tag=mj_vivant_{i}"
        W(
            fn / f"soiree/fin_{i}.mcfunction",
            "$scoreboard players set $(nom) mj_rang 0\n"
            f"$execute if score #{i}_x mj_n matches 0 if entity {who}] run scoreboard players set $(nom) mj_rang 101\n"
            f"$execute if score #{i}_x mj_n matches 0 if entity {who},tag={placed(g)}]"
            " run scoreboard players operation $(nom) mj_rang = $(nom) mj_place\n"
            + count
            + (f"$execute as {who}] at @s run function {NS}:{i}/oublie\n" if g in LATE_JOIN else "")
            + f"$tag @a[name=$(nom)] remove mj_vivant_{i}\n",
        )
    for how, value in (("gagne", 1), ("egal", 100)):  # 100: still in when the time was up
        W(
            fn / f"soiree/{how}_{i}.mcfunction",
            "$scoreboard players set $(nom) mj_rang 0\n"
            f"$execute if score #{i}_x mj_n matches 0 if entity @a[name=$(nom),tag=mj_vivant_{i}]"
            f" run scoreboard players set $(nom) mj_rang {value}\n"
            f"{count}"
            f"$tag @a[name=$(nom)] remove mj_vivant_{i}\n"
            + (f"scoreboard players set #{i}_g mj_n 1\n" if value == 1 else ""),
        )
    if "of" in g:
        continue
    if g in MAPPED:  # everybody who does not play comes out, from its own maps too: one is drawn for all
        halls = HALLS(g)
        W(
            fn / f"soiree/aller_{i}.mcfunction",
            "\n".join(
                rejouer.forget()
                + [f"function {NS}:soiree/libres"]
                + shout("@a[tag=mj_libre]", "prochain jeu", g["name"], g["hexa"])
                + [f"execute as @a[tag=mj_libre,tag=!mj_hub] at @s run {leave}"]
                + [f"schedule function {NS}:soiree/entrer_{i} 50t"]
            )
            + "\n",
        )
        W(
            fn / f"soiree/entrer_{i}.mcfunction",
            "\n".join(
                [f"execute unless entity @a[{LOBBY}] run return 0", f"function {NS}:carte/{i}/tire"]
                + [
                    line
                    for k, o in enumerate(halls, 1)
                    for line in (
                        f"execute if score #tire mj_n matches {k} run tellraw @a[{LOBBY}] "
                        + SNBT(
                            [
                                "",
                                {"text": "◆ ", "color": "#ff9ecf"},
                                {"text": g["name"], "color": g["hexa"], "bold": True},
                                {"text": ", carte ", "color": "gray"},
                                {"text": o["map"], "color": "white", "bold": True},
                            ]
                        ),
                        f"execute if score #tire mj_n matches {k} as @a[{LOBBY}] at @s"
                        f" run {veille.enter(NS, o['id'])}",
                    )
                ]
            )
            + "\n",
        )
        continue
    if g in DUELS:  # everybody comes out, those of its rooms too, then is shared out between them
        halls = [o["id"] for o in HALLS(g)]
        W(
            fn / f"soiree/aller_{i}.mcfunction",
            "\n".join(
                rejouer.forget()
                + [f"scoreboard players set #{o}_x mj_n 1" for o in halls]
                + [veille.wake(NS, i)]
                + [f"function {NS}:soiree/libres"]
                + [f"tag @a[tag=mj_vivant_{o}] add mj_libre" for o in halls]
                + shout("@a[tag=mj_libre]", "prochain jeu", g["name"], g["hexa"])
                + [f"execute as @a[tag=mj_libre,tag=!mj_hub] at @s run {leave}"]
                + [f"schedule function {NS}:soiree/entrer_{i} 50t"]
            )
            + "\n",
        )
        W(fn / f"soiree/entrer_{i}.mcfunction", f"function {NS}:salon/{i}/repartit\n")
        continue
    W(
        fn / f"soiree/aller_{i}.mcfunction",
        "\n".join(
            rejouer.forget()
            + [veille.wake(NS, i)]
            + [f"function {NS}:soiree/libres"]
            + shout(f"@a[tag=mj_libre,tag=!mj_{i}]", "prochain jeu", g["name"], g["hexa"])
            + [f"execute as @a[tag=mj_libre,tag=!mj_hub,tag=!mj_{i}] at @s run {leave}"]
            + [f"schedule function {NS}:soiree/entrer_{i} 50t"]
        )
        + "\n",
    )
    W(
        fn / f"soiree/entrer_{i}.mcfunction",
        f"function {NS}:places/{i}/partage\n"
        if "most" in g
        else f"execute as @a[{LOBBY}] at @s run {veille.enter(NS, i)}\n",
    )
W(
    fn / "soiree/rappel.mcfunction",  # nobody scores in a game cut short
    "\n".join(
        rejouer.forget()
        + [f"scoreboard players set #{g['id']}_x mj_n 1" for g in ALL]
        + [f"schedule clear {NS}:soiree/entrer_{g['id']}" for g in GAMES]
        + [f"schedule clear {NS}:{g['id']}/sortie" for g in OWN]
        + shout("@a", "retour au hub", NAME, "#ff9ecf")
        + [f"execute as @a[tag=!mj_hub] at @s run {leave}"]
    )
    + "\n",
)
W(
    fn / "soiree/libres.mcfunction",  # who is not in the middle of a game
    "tag @a add mj_libre\n" + "".join(f"tag @a[tag=mj_vivant_{g['id']}] remove mj_libre\n" for g in ALL),
)
# Pills at the top of the screen (hud.py): line 1 says where you are, line 2 is live. No side board.
import hud
from hud import pill, raw, row, seg

ST = f"{NS}:hud"
GR = "#c9cfdb"
NEED = {
    "tnt_run": ("tnt", "#ff6b5e"),
    "spleef": ("neige", "#7fe3ff"),
    "jump": ("torii", "#9be37a"),
    "hide_seek": ("loupe", "#d59bff"),
    "murder": ("dague", "#ff85a8"),
    "loup_garou": ("loup", "#ffb35c"),
    "build_battle": ("pinceau", "#ffd65c"),
    "dropper": ("puits", "#7fb2ff"),
    "de_a_coudre": ("goutte", "#5fe0c8"),
    "hikabrain": ("pont", "#9fa8ff"),
    "bedwars": ("lit_rouge", "#ff8fa8"),
    "rush": ("eclair", "#ffa45c"),
    "tours": ("donjon", "#d8e06a"),
    "towers": ("pagode", "#8fd9c4"),
    "hanako": ("fantome", "#cbbcf2"),
    "kamikakushi": ("sapin", "#b9c8e8"),
    "bateaux": ("bateau", "#8fe0ff"),
    "block_party": ("musique", "#ff8fe0"),
    "elytres": ("aile", "#a8d8ff"),
    "gun_game": ("eventail", "#ffb03b"),
    "peinture": ("pinceau", "#ff9ad5"),
    "banniere": ("banniere", "#ff8a5c"),
    "pictionary": ("palette", "#8fe3b0"),
    "telephone": ("combine", "#ffb38a"),
    "imposteur": ("masque", "#ff7a7a"),
}


def newbar(b, name=None):
    return [
        f'bossbar add {b} ""',
        f"bossbar set {b} color white",
        f"bossbar set {b} max 1",
        f"bossbar set {b} value 0",
    ] + ([f"bossbar set {b} name " + SNBT(name)] if name else [])


LOOK = [
    f"data modify storage {ST} n set value " + SNBT([hud.join(str(i)) for i in range(100)]),
    f"data modify storage {ST} z set value " + SNBT([hud.join(f"{i:02d}") for i in range(100)]),
]
charge += [
    f"execute unless score #carte mj_n matches {MAP} run schedule function {NS}:construire 40t",
    f"execute if score #rate mj_n matches 1 run schedule function {NS}:construire 40t",
    f"execute if score #carte mj_n matches {MAP} unless score #revision mj_n matches {REVISION} run schedule function {NS}:deco 200t",
    f"scoreboard players set #revision mj_n {REVISION}",
]  # first start: draw the map; after an update: its signs and characters
charge += [
    f"bossbar remove {NS}:{k}" for k in ("hub", *[g["id"] for g in GAMES])
]  # bars of the older versions
charge += LOOK + ["scoreboard players set #60 mj_n 60"]
W(fn / "hud/lit.mcfunction", f"$data modify storage {ST} t.$(vers) set from storage {ST} $(table)[$(i)]\n")


def put(score, to, table="n"):  # a score becomes ready-made digits
    return [
        f"execute store result storage {ST} a.i int 1 run scoreboard players get {score} mj_n",
        f'data modify storage {ST} a merge value {{vers:"{to}",table:"{table}"}}',
        f"function {NS}:hud/lit with storage {ST} a",
    ]


MAY_FLY = "nbt={abilities:{mayfly:1b}}"
W(fn / "sol.mcfunction", "gamemode survival @s\ngamemode adventure @s\n")
sec = [
    "scoreboard players set #t mj_n 0",
    # The right to fly of the lobby: who flies loses it now. Reading it means reading all of a player, a fifth of a
    # millisecond: only those who have just come, then everybody from time to time.
    f"execute in {DIM} as @a[distance=0..,gamemode=adventure,predicate={NS}:vole]"
    f" unless items entity @s armor.chest elytra run function {NS}:sol",
    f"execute in {DIM} as @a[distance=0..,gamemode=adventure,scores={{mj_sol=1..}},{MAY_FLY}] run function {NS}:sol",
    "scoreboard players remove @a[scores={mj_sol=1..}] mj_sol 1",
    "scoreboard players add #sol mj_n 1",
    f"execute if score #sol mj_n matches 10.. in {DIM} as @a[distance=0..,gamemode=adventure,{MAY_FLY}]"
    f" run function {NS}:sol",
    "execute if score #sol mj_n matches 10.. run scoreboard players set #sol mj_n 0",
    f"execute in {DIM} as @a[distance=0..,{WATCHING}] unless score @s mj_tenu matches 1.."
    f" unless score @s mj_retour matches 1.. run function {NS}:spectre/aide",
    *[
        f"execute in minecraft:overworld run bossbar set {NS}:hub_{k} players @a[distance=0..]"
        for k in (1, 2)
    ],
    *duel_sec,
    # what a crash left: each arena once, then only those that are awake
    f"execute if score #reprise mj_n matches 1 run function {NS}:arene/reprise",
    f"execute if score #eveillees mj_n matches 1.. run function {NS}:arene/seconde",
]
arena_sec = {}
charge += newbar(f"{NS}:hub_1") + newbar(f"{NS}:hub_2")
TIME = (raw("$(m)", "#ffd65c"), seg(":", "#ffd65c"), raw("$(s)", "#ffd65c"))
GAME_CLOCK = pill("horloge", *TIME)


def bed_pills(i, teams):
    """A pill for each team still in the game: its bed, broken or not, and how many players it has left."""
    lines = [f"data modify storage {ST} t.eq set value []"]
    for t in teams:
        k = t.n
        lines += put(f"#{i}_nb_{k}", f"v{k}")
        for up, icon in ((1, f"lit_{t.key}"), (0, "lit_casse")):
            W(
                fn / f"hud/{i}_eq{k}_{up}.mcfunction",
                f"$data modify storage {ST} t.eq append value "
                + SNBT({"text": "", "extra": [*pill(icon, raw(f"$(v{k})", t.hexa)), {"text": hud.GAP}]})
                + "\n",
            )
            lines.append(
                f"execute if score #{i}_en_{k} mj_n matches 1 if score #{i}_lit_{k} mj_n matches {up}"
                f" run function {NS}:hud/{i}_eq{k}_{up} with storage {ST} t"
            )
    lines.append(
        f'execute unless data storage {ST} t.eq[0] run data modify storage {ST} t.eq append value {{text:""}}'
    )
    W(fn / f"hud/{i}_equipes.mcfunction", "\n".join(lines) + "\n")
    return [f"execute if score #{i}_p mj_n matches 2 run function {NS}:hud/{i}_equipes"], ["$(eq)"]


DUEL_BAR = {
    g["id"]: DUEL[g["game"]].pills(
        SimpleNamespace(
            row=row,
            pill=pill,
            seg=seg,
            raw=raw,
            put=put,
            time=TIME,
            live=GAME_CLOCK,
            col=NEED[BASE_OF(g)][1],
            teams=bed_pills,
        ),
        g["id"],
    )
    for g in DUELS
}
# The rooms of the duels, and what a player asks for (salles.py)
NAMED = lambda g, *more: row(
    pill(NEED[BASE_OF(g)][0], seg(g["name"], NEED[BASE_OF(g)][1])),
    *more,
    pill("carte", seg(g["map"], "#8fe08f")),
)
lobby = SimpleNamespace(
    W=W,
    fn=fn,
    NS=NS,
    SNBT=SNBT,
    nowhere=LOBBY,
    where=lambda g: NUMBER[g["id"]],
    bar_of=lambda g, mode: NAMED(g, pill("epees", seg(mode, "white"))),
    leave=leave,
)
CHOICES = [g for g in GAMES if g in MAPPED]
FEW = [g for g in GAMES if "most" in g]
ALONE = [
    g for g in GAMES if g not in DUELS + MAPPED + FEW
]  # nothing to choose nor to count: one simply enters
lines = places.shared(lobby, [(NUMBER[g["id"]], g["id"]) for g in FEW])
sec += lines["second"]
charge += lines["load"]
ENTER = lambda g: (
    f"carte/{BASE_OF(g)}/va_{g['id']}"
    if g in CHOICES or BASE_OF(g) in {c["id"] for c in CHOICES}
    else f"salon/{BASE_OF(g)}/va_{g['id']}"
    if g in DUELS
    else f"places/{g['id']}/va"
    if g in FEW
    else "rejouer/entre"
)
again = rejouer.write(
    lobby,
    [
        SimpleNamespace(
            number=NUMBER[g["id"]],
            id=g["id"],
            late=g in LATE_JOIN,
            enter=ENTER(g),
            count=f"salon/{BASE_OF(g)}/compte" if g in DUELS else None,
            open=f"{g['id']}/ouvert" if g in DUELS else None,
            timed=g in OWN,
            race=g in RACES,
        )
        for g in ALL
    ],
)
lines = cartes.shared(
    lobby,
    [
        order
        for g in CHOICES
        for order in cartes.maps(g, HALLS(g), lobby, number=NUMBER[g["id"]], race=g in RACES)
    ]
    + [places.limit(g, lobby, MOST(g)) for g in FEW]
    + [(NUMBER[g["id"]], veille.enter(NS, g["id"])) for g in ALONE]
    + again["orders"],
)
tick += ["# Maps", *lines["tick"], "# Play again", *again["tick"]]
sec += lines["second"] + again["second"]
charge += lines["load"] + again["load"]
OPENED = [g for g in GAMES if g in DUELS]
for g in OPENED:
    salles.rooms(g, HALLS(g), lobby, number=NUMBER[g["id"]], teams=len(g["bases"]))
lines = salles.shared(lobby, [(NUMBER[g["id"]], g["id"]) for g in OPENED])
tick += ["# Rooms", *lines["tick"]]
sec += lines["second"]
charge += lines["load"]
lines = veille.write(lobby, DIM, [(NUMBER[g["id"]], g["id"], PLAYED_ON[g["id"]], flown(g)) for g in ALL], MAP)
tick += ["# Sleeping arenas", *lines["tick"]]
SLEEP = lines["load"]


def follow(g):
    """How a member of a group enters the arena of their leader: an order, and the one that makes a team."""
    i, base = g["id"], BASE_OF(g)
    if g in DUELS:
        return f"function {NS}:salon/{base}/suit_{i}", f"function {NS}:salon/{base}/ensemble_{i}"
    if g in MAPPED or base in {o["id"] for o in MAPPED}:
        return f"function {NS}:carte/{base}/va_{i}", None
    if "most" in g:
        return f"function {NS}:places/{i}/va", None
    watch = {
        "text": "[Regarder]",
        "color": "#ff9ecf",
        "bold": True,
        "click_event": {"action": "run_command", "command": f"{g['arena'].lower()} spectate"},
        "hover_event": {"action": "show_text", "value": "Suivre la partie du groupe"},
    }
    late = {"text": "La partie a déjà commencé.  ", "color": GR}
    W(
        fn / f"groupe/entre_{i}.mcfunction",
        (
            ""
            if g in LATE_JOIN
            else f"execute if score #{i}_p mj_n matches 2..3 run return run tellraw @s {SNBT(['', late, watch])}\n"
        )
        + f"{veille.enter(NS, i)}\n",
    )
    return f"function {NS}:groupe/entre_{i}", None


charge += records.write(lobby, [g["id"] for g in RACES])
assert all(BASE_OF(g) in {o["id"] for o in MAPPED} for g in RACES)  # the choice of a map tells the records
lines = groupes.write(lobby, [(NUMBER[g["id"]], g["id"], *follow(g)) for g in ALL])
W(
    pack / f"data/{NS}/loot_table/tete.json",  # the head of a player holds their name
    J(
        {
            "pools": [
                {
                    "rolls": 1,
                    "entries": [
                        {
                            "type": "minecraft:item",
                            "name": "minecraft:player_head",
                            "functions": [{"function": "minecraft:fill_player_head", "entity": "this"}],
                        }
                    ],
                }
            ]
        }
    ),
)
tick += ["# Groups", *lines["tick"]]
sec += lines["second"]
charge += lines["load"]
# Where nobody hides and no colour tells a team
NO_PUSH = (
    "jump",
    "dropper",
    "de_a_coudre",
    "bateaux",
    "block_party",
    "elytres",
    "gun_game",
    "pictionary",
    "telephone",
)
lines = titres.write(
    lobby,
    *(
        [NUMBER[g["id"]] for g in ALL if BASE_OF(g) in games]
        for games in (("tnt_run", "spleef", *NO_PUSH), NO_PUSH)
    ),
)
sec += lines["second"]
charge += lines["load"]
# What tells an arena from the others of its game
SPOT = lambda g: (
    f"salle {HALLS(next(o for o in GAMES if o['id'] == BASE_OF(g))).index(g) + 1}" if g in DUELS else g["map"]
)
lobby.small = SC
lines = fondateur.write(
    lobby,
    [
        SimpleNamespace(
            number=NUMBER[g["id"]],
            id=g["id"],
            base=BASE_OF(g),
            name=next(o["name"] for o in GAMES if o["id"] == BASE_OF(g)),
            place=SPOT(g),
            icon=next(o["icon"] for o in GAMES if o["id"] == BASE_OF(g)),
            enter=follow(g)[0],
            timed=g in OWN,
        )
        for g in ALL
    ],
)
tick += ["# The founder", *lines["tick"]]
sec += lines["second"]
charge += lines["load"]
lobby.data = lambda path, content: W(pack / f"data/{NS}/{path}", J(content))
PROFILES = [
    SimpleNamespace(
        id=g["id"],
        name=g["name"],
        icon=g["icon"],
        hexa=g["hexa"],
        races=[(o["map"], o.get("best", "mj_record")) for o in HALLS(g)] if g in RACES else [],
    )
    for g in GAMES
]
PLAYED = {
    g["id"]: SimpleNamespace(
        number=NUMBER[g["id"]], id=g["id"], base=BASE_OF(g), placed=placed(g), race=g in RACES
    )
    for g in ALL
}
lines = profil.write(lobby, list(PLAYED.values()), PROFILES)
tick += ["# Quarters of the lobby", *quartiers.TICK(NS)]
sec += quartiers.SECOND
charge += quartiers.LOAD
tick += ["# Profiles", *lines["tick"]]
sec += lines["second"]
charge += lines["load"]
for g in ALL:
    i = g["id"]
    b = f"{NS}:{i}"
    ic, col = NEED[BASE_OF(g)]
    charge += newbar(b + "_1", NAMED(g)) + newbar(b + "_2")
    if g in DUELS:
        charge.append(
            f"execute unless score #{i}_mode mj_n matches 1.. run function {NS}:{i}/mode_{max(g['modes'])}"
        )
    # In the lobby, line 2 only names the games somebody plays: it stays short whatever their number
    if g in GAMES:
        W(
            fn / f"hud/{i}_hub.mcfunction",
            f"$data modify storage {ST} t.jeux append value "
            + SNBT(
                {
                    "text": "",
                    "extra": [
                        *pill(ic, seg(g["name"] + " ", col), raw(f"$({i}_tout)", "white")),
                        {"text": hud.GAP},
                    ],
                }
            )
            + "\n",
        )
    # phases told by the arena itself: 0 waiting, 1 countdown, 2 game, 3 end
    for k, t in ((0, 0), (1, GATHER(g) + 1), (2, 60 * g.get("minutes", 5)), (3, 9 if g in OWN else 6)):
        W(
            fn / f"phase/{i}_{k}.mcfunction",
            # everybody left in the middle of the day: the other arenas get their evening back
            (
                f"execute unless score #{i}_p mj_n matches 0 run function {NS}:{i}/pret\n"
                if g in LOUP + HANAKO + KAMI and k == 0
                else ""
            )
            + (rejouer.finished(NS, PLAYED[i]) if k == 3 else rejouer.left(PLAYED[i]) if k == 0 else "")
            + f"scoreboard players set #{i}_p mj_n {k}\nscoreboard players set #{i}_s mj_n {t}\n"
            + (f"scoreboard players set #{i}_d mj_n 0\n" if k < 2 else "")
            + (
                f"scoreboard players set #{i}_g mj_n 0\nscoreboard players set #{i}_x mj_n 0\n"
                f"scoreboard players set #{i}_prof mj_n 0\ntag @a remove mj_vivant_{i}\n"
                if k == 1
                else ""
            )
            + (fondateur.taken(i) if k == 2 else "")
            + (veille.guard(NS, i) if k == 1 else "")
            + (f"function {NS}:{i}/{'depart' if k == 2 else 'pret'}\n" if g in OWN and k in (1, 2) else "")
            + (
                f"execute as @a[tag=mj_vivant_{i},tag=!mj_arrive,scores={{mj_etape=0..}}] at @s run function {NS}:{i}/perdu\n"
                if g in RACES and k == 3
                else ""
            )
            + (profil.feast(NS, PLAYED[i]) if k == 3 else ""),
        )
    arena_sec[i] = [
        f"tag @a[tag=mj_vivant_{i},tag=!mj_{i}] remove mj_vivant_{i}",
        f"execute store result score #{i} mj_n if entity @a[tag=mj_{i}"
        f",scores={{mj_lieu={NUMBER[i]}}}]",  # who watches is not one of the players
        f"execute store result score #{i}_vie mj_n if entity @a[tag=mj_{i},"
        + (
            f"tag={hide_mark(g)}_cache]"
            if g in HIDE
            else "tag=mj_mu_vivant]"
            if g in MURDER
            else "tag=mj_lg_vivant]"
            if g in LOUP
            else "tag=mj_bb_joue]"
            if g in BUILD
            else "tag=mj_dc_joue]"
            if g in DAC
            else "tag=mj_bp_joue]"
            if g in PARTY
            else "tag=mj_pi_joue]"
            if g in PICTO
            else "tag=mj_te_joue]"
            if g in PHONE
            else "tag=mj_im_vivant]"
            if g in PALACE
            else "tag=mj_hn_vivant]"
            if g in HANAKO
            else "tag=mj_km_vivant]"
            if g in KAMI
            else "tag=mj_pv,tag=!mj_pv_fini]"
            if g in FIGHTS
            else f"tag=mj_vivant_{i}]"
            if g in RACES
            else "gamemode=survival]"
        ),
        f"execute if score #{i}_s mj_n matches 1.. run scoreboard players remove #{i}_s mj_n 1",
        # not before the end is over: its plugin still refuses the next players
        f"execute unless score #{i} mj_n matches 1.. unless score #{i}_p mj_n matches 3 run function {NS}:phase/{i}_0",
        f"execute unless score #{i}_p mj_n matches 0..3 run function {NS}:phase/{i}_0",
        f"execute if score #{i}_p mj_n matches 3 if score #{i}_s mj_n matches 0 run function {NS}:phase/{i}_0",
        f"execute if score #{i}_p mj_n matches 2 run scoreboard players operation #{i}_d mj_n > #{i}_vie mj_n",
        f"scoreboard players operation #m mj_n = #{i}_s mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        f"scoreboard players operation #s mj_n = #{i}_s mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        *(race_clock(i) if g in RACES else own_sec.get(i, ())),
        *put(f"#{i}", i),
        *([*put(f"#{i}_cap", "cap")] if g in DUELS else []),
        *put(f"#{i}_vie", "v"),
        *put(f"#{i}_d", "d"),
        *put("#m", "m"),
        *put("#s", "s", "z"),
        *put("#s", "s1"),
        *([*put(f"#{i}_voix", "a"), *put(f"#{i}_votants", "b")] if g in BUILD else []),
        *([*put(f"#{i}_pose", "a"), *put(f"#{i}_but", "b")] if g in HANAKO + KAMI else []),
        *([*put(f"#{i}_manche", "a")] if g in PARTY else []),
        *([*put(f"#{i}_tour", "a"), *put(f"#{i}_tours", "b")] if g in PICTO else []),
        *([*put(f"#{i}_pas", "a"), *put(f"#{i}_n", "b"), *put(f"#{i}_h", "c")] if g in PHONE else []),
        *([*put(f"#{i}_tete", "a")] if g in GUN else []),
        *(DUEL_BAR[i][0] if g in DUELS else []),
        *[f"bossbar set {b}_{k} players @a[tag=mj_{i}]" for k in (1, 2)],
        *[
            f"execute if score #{i}_p mj_n matches {k} run function {NS}:hud/{i}_{k} with storage {ST} t"
            for k in range(4)
        ],
        veille.count(NS, i),
    ]
    of = (
        (seg("/", GR), raw("$(cap)", GR), seg(" joueurs", GR))
        if g in DUELS
        else (seg(f"/{MOST(g)} joueurs", GR),)
    )
    many = pill("gens", raw(f"$({i})", "white"), *of)
    left = lambda col, text: (raw("$(v)", col), seg("/", GR), raw("$(d)", GR), seg(text, GR))
    digits = lambda col: (raw("$(m)", col), seg(":", col), raw("$(s)", col))
    time = digits("#ffd65c")
    live = pill("horloge", *time)
    # the last one that applies wins
    playing = [("", row(pill("coeur", *left("#ff8a8a", " en vie")), live))]
    if g in RACES:
        top = pill("coupe", *left("#9be37a", g.get("words", {}).get("top", " au sommet")))
        playing = [
            ("", row(top, live)),
            (
                f"execute if score #{i}_f mj_n matches 1.. run ",
                row(top, pill("sablier", seg("Fin dans ", GR), *digits("#ff8a8a"))),
            ),
        ]
    if g in HIDE:
        alone, before = (f"execute {c} run " for c in hide_when(i))
        playing = [
            ("", row(pill("oeil", *left("#d59bff", " cachés")), live)),
            (
                before,
                row(
                    pill("oeil", raw("$(v)", "#d59bff"), seg(" cachés", GR)),
                    pill("sablier", seg("Chercheurs dans ", GR), *time),
                ),
            ),
            (alone, row(pill("oeil", seg("Visite libre", "#d59bff")), live)),
        ]
    if g in MURDER:
        visit, before = (f"execute {c} run " for c in murder_when(i))
        lives = pill("coeur", *left("#ff8a8a", " en vie"))
        playing = [
            ("", row(lives, live)),
            (before, row(lives, pill("sablier", seg("Armes dans ", GR), *time))),
            (
                visit,
                row(
                    pill("oeil", seg("Visite libre ", "#ff85a8"), raw(f"$({i})", "white"), seg("/4", GR)),
                    live,
                ),
            ),
        ]
    if g in LOUP:
        visit, states = loup_when(i)
        lives = pill("coeur", *left("#ff8a8a", " en vie"))
        playing = [
            ("", row(lives)),
            *((f"execute {c} run ", row(lives, pill("sablier", seg(name, GR), *time))) for name, c in states),
            (
                f"execute {visit} run ",
                row(
                    pill(
                        "oeil",
                        seg("Visite libre ", "#ffb35c"),
                        raw(f"$({i})", "white"),
                        seg(f"/{LOUP_PLAYERS}", GR),
                    ),
                    live,
                ),
            ),
        ]
    if g in DAC:
        alone, turn = dac_when(i)
        lives = pill("coeur", *left("#ff8a8a", " en vie"))
        jump = pill("sablier", seg("Saut dans ", GR), raw("$(s1)", "#ffd65c"))
        train = pill("goutte", seg("Entraînement", "#5fe0c8"))
        playing = [
            ("", row(lives)),
            (f"execute {turn} run ", row(lives, jump)),
            (f"execute {alone} run ", row(train)),
            (f"execute {alone} {turn} run ", row(train, jump)),
        ]
    if g in PARTY:
        alone, called = bal.when(i)
        rounds = pill("musique", seg("Manche ", GR), raw("$(a)", "#ff8fe0"))
        lives = pill("coeur", *left("#ff8a8a", " en piste"))
        run = pill("sablier", seg("Cours ! ", GR), raw("$(s1)", "#ffd65c"))
        train = pill("coeur", seg("Entraînement", "#ff8fe0"))
        playing = [
            ("", row(rounds, lives)),
            (f"execute {called} run ", row(rounds, lives, run)),
            (f"execute {alone} run ", row(rounds, train)),
            (f"execute {alone} {called} run ", row(rounds, train, run)),
        ]
    if g in PICTO:
        alone, states = pictionary.when(i)
        turns = pill("palette", seg("Dessin ", GR), raw("$(a)", col), seg("/", GR), raw("$(b)", GR))
        playing = [
            ("", row(turns, live)),
            (
                f"execute {states[pictionary.CHOOSE]} run ",
                row(turns, pill("sablier", seg("Choix du mot", GR))),
            ),
            (f"execute {states[pictionary.SHOW]} run ", row(turns)),
            (f"execute {alone} run ", row(pill("palette", seg("Toile libre", col)))),
        ]
    if g in PHONE:
        alone, reveal = telephone.when(i)
        steps = pill("combine", seg("Étape ", GR), raw("$(a)", col), seg("/", GR), raw("$(b)", GR))
        story = pill("combine", seg("Histoire ", GR), raw("$(c)", col), seg("/", GR), raw("$(b)", GR))
        playing = [
            ("", row(steps, live)),
            (f"execute {reveal} run ", row(story)),
            (f"execute {alone} run ", row(pill("palette", seg("Toile libre", col)))),
        ]
    if g in PALACE:
        visit, states = imposteur.when(i)
        lives = pill("coeur", *left("#ff8a8a", " en vie"))
        # the tasks of everybody: a drawn gauge, chosen by the rules
        work = pill("masque", raw("$(g)", "white") | {"font": annonces.FONT})
        meet = lambda name: pill("sablier", seg(name, GR), *time)
        free = pill(
            "oeil", seg("Visite libre ", col), raw(f"$({i})", "white"), seg(f"/{imposteur.PLAYERS}", GR)
        )
        playing = [
            ("", row(lives, work, live)),
            *((f"execute {c} run ", row(lives, meet(name))) for name, c in states),
            (f"execute {visit} run ", row(free, live)),
        ]
    if g in GUN:
        best = pill("eventail", seg("Meilleure arme ", GR), raw("$(a)", col), seg(f"/{armes.LAST}", GR))
        train = pill("eventail", seg("Contre la montre", col))
        playing = [("", row(best, live)), (f"execute {armes.when(i)} run ", row(train, live))]
    if g in HANAKO:
        soon, open_ = (f"execute {c} run " for c in hanako_when(i))
        lives = pill("coeur", *left("#ff8a8a", " en vie"))
        found = pill("fantome", raw("$(a)", "#ffd65c"), seg("/", GR), raw("$(b)", GR), seg(" talismans", GR))
        playing = [
            ("", row(found, lives, live)),
            (soon, row(lives, pill("sablier", seg("La porte cède dans ", GR), *digits("#ff8a8a")))),
            (open_, row(lives, pill("torii", seg("Fuyez ! ", "#9be37a"), *digits("#ff8a8a")))),
        ]
    if g in KAMI:
        dolls, flight, forest, below, *later = (f"execute {c} run " for c in kami_when(i))
        many_ = pill("gens", *left("white", " voyageurs"))
        found = pill("sapin", raw("$(a)", "#ffd65c"), seg("/", GR), raw("$(b)", GR), seg(" poupées", GR))
        playing = [
            ("", row(pill("sapin", seg("Chapitre 1 : l'arrêt", "#b9c8e8")), many_)),
            (forest, row(pill("sapin", seg("Chapitre 2 : la forêt", "#b9c8e8")), many_)),
            (dolls, row(found, many_)),
            (below, row(pill("sapin", seg("Sous la clairière", "#ff8a8a")), many_)),
            (flight, row(pill("torii", seg("Fuyez !", "#ff8a8a")), many_)),
            *[
                (when_, row(pill("sapin", seg(f"Chapitre {c} : {name}", "#b9c8e8")), many_))
                for when_, c, name in zip(
                    later,
                    (3, 4, 5, 6, 6),
                    ("le village", "le médecin", "l'arbre", "la fuite", "le dernier train"),
                )
            ],
        ]
    if g in DUELS:
        playing = [
            *DUEL_BAR[i][1],
            (
                f"execute if score #{i}_t mj_n matches ..4 run ",
                row(many, pill("sablier", seg("Choix des équipes", GR))),
            ),
        ]
    if g in BUILD:
        visit, states = build_when(i)
        what = pill("pinceau", raw("$(theme)", "#ffd65c"))
        count = lambda text: pill("sablier", seg(text, GR), *time)
        votes = pill("oeil", seg("Notes ", GR), raw("$(a)", "white"), seg("/", GR), raw("$(b)", GR))
        playing = [
            ("", row(what)),
            (f"execute {states[1]} run ", row(what, count("Départ dans "))),
            (f"execute {states[2]} run ", row(what, live)),
            (f"execute {states[4]} run ", row(what, votes, count(""))),
            (
                f"execute {visit} run ",
                row(
                    pill("pinceau", seg("Atelier libre ", "#ffd65c"), raw(f"$({i})", "white"), seg("/3", GR)),
                    live,
                ),
            ),
        ]
    for k, rows in enumerate(
        (
            [("", row(many, pill("sablier", seg("En attente", GR))))],
            [("", row(many, pill("sablier", seg("Départ dans ", GR), raw("$(s1)", "#ffd65c"))))],
            playing,
            [("", row(pill("coupe", seg("Partie finie", "#ffd65c"))))],
        )
    ):
        W(
            fn / f"hud/{i}_{k}.mcfunction",
            "".join(
                ("$" if "$(" in (t := SNBT(r).replace('"$(eq)"', "$(eq)")) else "")
                + f"{when}bossbar set {b}_2 name {t}\n"
                for when, r in rows
            ),
        )
# The player list says what each one is doing, in place of a number
status = lambda *parts: (
    "scoreboard players display numberformat @s mj_tab fixed "
    + SNBT(["", *({"text": text, "color": color} for text, color in parts)])
)
named = lambda g: (
    ("● ", g["color"]),
    (next(o["name"] for o in GAMES if o["id"] == BASE_OF(g)), g["color"]),
)
STATES = (("0..1", " en attente", "#ffd65c"), ("2..3", " en jeu", "#9be37a"))
W(
    fn / "statut.mcfunction",
    "scoreboard players set @s mj_tab 0\n"
    f"execute unless score @s mj_lieu matches 1.. run return run {status(('au hub', GR))}\n"
    + "\n".join(veille.of(NS, "@s mj_lieu", f"function {NS}:arene/statut"))
    + "\n",
)
W(fn / "arene/statut.mcfunction", f"$function {NS}:arene/$(i)_statut\n")
for g in ALL:
    W(
        fn / f"arene/{g['id']}_statut.mcfunction",
        f"execute if score @s mj_lieu matches {numeros.WATCHING} run return run {status(*named(g), (' regarde', GR))}\n"
        + "".join(
            f"execute if score #{g['id']}_p mj_n matches {when} run return run "
            + status(*named(g), (words, color))
            + "\n"
            for when, words, color in STATES
        ),
    )
sec.append(f"execute as @a run function {NS}:statut")
# In the lobby a game counts the players of all its rooms
totals = [
    line
    for g in GAMES
    for line in (
        f"scoreboard players operation #{g['id']}_tout mj_n = #{g['id']} mj_n",
        *[f"scoreboard players operation #{g['id']}_tout mj_n += #{o['id']} mj_n" for o in HALLS(g)[1:]],
    )
]
W(
    fn / "arene/seconde.mcfunction",
    "\n".join(
        ["scoreboard players set #eveillees mj_n 0"]
        + [
            f"execute if score #{i}_veille mj_n matches 1.. run scoreboard players add #eveillees mj_n 1"
            for i in arena_sec
        ]
        + totals
    )
    + "\n",
)
W(
    fn / "arene/reprise.mcfunction",
    "scoreboard players set #reprise mj_n 0\n"
    + "".join(
        f"execute unless score #{i}_veille mj_n matches 1.. run function {NS}:arene/{i}_sec\n"
        for i in arena_sec
    )
    + "scoreboard players set #eveillees mj_n 1\n",  # « arene/seconde » comes next, for the totals
)
for i, own in arena_sec.items():
    own.append(profil.second(NS, PLAYED[i]))
    W(fn / f"arene/{i}_sec.mcfunction", "\n".join(own) + "\n")
lobby_sec = [
    "execute store result score #tous mj_n if entity @a",
    *put("#tous", "tous"),
    f"data modify storage {ST} t.jeux set value []",
]
for g in GAMES:
    i = g["id"]
    title = f"@e[type=text_display,tag=mj_titre_{i},limit=1]"
    lobby_sec += [  # writing the 25 titles each second took as long as four games
        f"execute unless score #{i}_tout mj_n = #{i}_tout_vu mj_n run function {NS}:accueil/porte_{i}",
        f"execute if score #{i}_tout mj_n matches 1.. run function {NS}:hud/{i}_hub with storage {ST} t",
    ]
    charge.append(f"scoreboard players set #{i}_tout_vu mj_n -1")
    deco.append(charge[-1])
    W(
        fn / f"accueil/porte_{i}.mcfunction",
        "\n".join(
            [
                *put(f"#{i}_tout", f"{i}_tout"),
                f"data modify entity {title} text set value "
                + SNBT(
                    [
                        {"text": SC(g["name"]) + "\n", "color": g["color"], "bold": True},
                        {"text": "● ", "color": "green", "bold": False},
                        {
                            "score": {"name": f"#{i}_tout", "objective": "mj_n"},
                            "color": "white",
                            "bold": True,
                        },
                        {"text": " " + SC("joueurs"), "color": "gray", "bold": False},
                    ]
                ),
                f"execute if entity {title} run scoreboard players operation #{i}_tout_vu mj_n = #{i}_tout mj_n",
            ]
        )
        + "\n",
    )
W(fn / "deco.mcfunction", "\n".join(deco) + "\n")
W(
    fn / "hud/hub.mcfunction",
    f"$bossbar set {NS}:hub_1 name "
    + SNBT(
        row(
            pill("fleur", seg(NAME, "#ff9ecf")),
            pill("gens", raw("$(tous)", "white"), seg(" en ligne", GR)),
        )
    )
    + f"\nexecute store success score #jeux mj_n if data storage {ST} t.jeux[0]"
    f"\nexecute if score #jeux mj_n matches 0 run bossbar set {NS}:hub_2 visible false"
    f"\nexecute if score #jeux mj_n matches 1 run bossbar set {NS}:hub_2 visible true"
    f"\nexecute if score #jeux mj_n matches 1 run function {NS}:hud/jeux with storage {ST} t\n",
)
W(
    fn / "hud/jeux.mcfunction",
    f"$bossbar set {NS}:hub_2 name "
    + SNBT({"text": "", "font": "minijeux:pastille", "shadow_color": 0, "extra": "$(jeux)"}).replace(
        '"$(jeux)"', "$(jeux)"
    )
    + "\n",
)
lobby_sec.append(f"function {NS}:hud/hub with storage {ST} t")
mist = [RP[i] for i in range(12, len(RP) - 10, 32)] + [(POOL[0] + 4, POOL[1] + 4), (POOL[0] - 4, POOL[1])]
for x, z in mist:
    lobby_sec.append(
        f"execute in minecraft:overworld positioned {x:.1f} {G + 1.3} {z:.1f} if entity @a[distance=..40] run particle white_ash ~ ~ ~ 3 0.4 3 0 10 normal"
    )
lobby_sec += [
    "scoreboard players add #son mj_n 1",
    f"execute if score #son mj_n matches 9.. run function {NS}:sons",
]
sec.append(f"execute in minecraft:overworld if entity @a[distance=0..] run function {NS}:accueil/seconde")
W(fn / "accueil/seconde.mcfunction", "\n".join(lobby_sec) + "\n")
snd = lambda x, y, z, n, v, p, d=24: (
    f"execute in minecraft:overworld positioned {x} {y} {z} run playsound {n} ambient @a[distance=..{d}] ~ ~ ~ {v} {p}"
)
# A click picks the berries of a vine, and its light goes with them: they grow again
berries = lambda B: {k: b for k, b in B.items() if "berries=true" in b}
assert not any(berries(ARENAS[g["id"]]) for g in ALL if g not in DUELS)  # a duel draws its own again
corner, vines = structures.structure(berries(HUB))  # 3,500 of them: as commands they would stay in memory
laid("vignes").write_bytes(vines)
W(
    fn / "vignes.mcfunction",
    "clear @a glow_berries\n"
    "execute in minecraft:overworld if entity @a[distance=0..] run "
    "place template {}:vignes {} {} {} none none 1.0 0 strict\n".format(NS, *corner),
)
W(
    fn / "sons.mcfunction",
    "\n".join(
        [
            "scoreboard players set #son mj_n 0",
            f"function {NS}:vignes",
            snd(POOL[0], G + 8, POOL[1], "block.amethyst_block.chime", 0.5, 0.7),
            snd(LANDING[0], G + 1, 58, "block.water.ambient", 0.25, 1),
            snd(FALLS[0] + 2, G + 8, FALLS[1], "block.water.ambient", 0.4, 1),
            snd(GROVE[0], G + 6, GROVE[1], "block.cherry_leaves.step", 0.5, 0.8),
            snd(BELL[0], G + 9, BELL[1], "block.bell.use", 0.08, 0.7, 30),
        ]
    )
    + "\n",
)
charge += SLEEP  # last: it needs the numbers and the places of the players
W(fn / "charge.mcfunction", "\n".join(charge) + "\n")
W(fn / "seconde.mcfunction", "\n".join(sec) + "\n")
W(pack / "data/minecraft/tags/function/load.json", J({"values": [f"{NS}:charge"]}))
W(fn / "tick.mcfunction", "\n".join(tick) + "\n")
# MineControl reads the numbers of the arenas here: those of its own files may be other ones
W(
    pack / "minecontrol.json",
    J({"revision": REVISION, "arenas": [[g["id"], BASE_OF(g)] for g in ALL]}),
)
W(pack / "data/minecraft/tags/function/tick.json", J({"values": [f"{NS}:tick"]}))

# ---------------------------------------------------------------- hub plugin: compass, menu, board
ak = S / "plugins/Akropolis"
A = lambda n: yaml.safe_load(base("Akropolis", n))
c = A("config.yml")
c["disabled-worlds"] = {"invert": True, "worlds": ["world"]}  # active in the hub only
for k in ("anti_wdl", "announcements", "anti_swear", "fight_mode", "groups", "launchpad"):
    c[k]["enabled"] = False
TITLE = GRAD % f"✿ {SC(NAME)} {KANJI} ✿"
c["scoreboard"]["enabled"] = False  # the pills replace it
c["tablist"]["enabled"] = False  # it takes its own away in the arenas: TAB shows it everywhere
c["world_settings"]["disable_mob_spawning"] = False  # the game rule already stops mobs; characters need it
c["double_jump"].update(cooldown=1, launch_power=1.1)
# The plugin refuses the double jump to whoever may use /fly, so to every operator: let them fly in the lobby
c["fly"]["force_on_join"] = True
c["join_leave_messages"].update(
    join_message="<dark_gray>[<green>+<dark_gray>] <white><player>",
    quit_message="<dark_gray>[<red>-<dark_gray>] <white><player>",
)
c["join_events"] = [
    "[GAMEMODE] adventure",
    f"[TITLE] {TITLE};<white>" + SC("ouvre ta boussole pour choisir un jeu") + ";1;3;1",
    "[SOUND] ENTITY_PLAYER_LEVELUP",
]
c["join_settings"]["firework"]["enabled"] = False
c["join_settings"]["clear_inventory"] = True
c["custom_join_items"]["items"] = {
    "boussole": {
        "material": "COMPASS",
        "amount": 1,
        "slot": 4,
        "glow": True,
        "cooldown": 0,
        "display_name": "<light_purple><b>Choisir un jeu</b> <gray>(clic droit)",
        "lore": ["<gray>Ouvre le menu des mini-jeux"],
        "actions": ["[COMMAND] jeux"],
    },
    "groupe": {
        "material": "PINK_PETALS",
        "amount": 1,
        "slot": 0,
        "glow": False,
        "cooldown": 0,
        "display_name": "<#ff9ecf><b>Jouer en groupe</b> <gray>(clic droit)",
        "lore": ["<gray>Invite tes amis : ils te suivent dans les jeux"],
        "actions": ["[COMMAND] party"],
    },
    "profil": profil.ITEM,
}
h = c["player_hider"]
h["not_hidden"].update(
    display_name="<gray>Joueurs : <green>visibles <gray>(clic droit)",
    lore=["<gray>Clique pour cacher les autres"],
)
h["hidden"].update(
    display_name="<gray>Joueurs : <red>cachés <gray>(clic droit)", lore=["<gray>Clique pour les revoir"]
)
W(ak / "config.yml", D(c))

# The player list, the same in the lobby and in the games. Its header starts over the pills at the top of the
# screen: a picture hides them (banniere.py), and the names come below. The plugin does nothing else.
c = yaml.safe_load(base("TAB", "config/config.yml", "config.yml"))
for k in ("tablist-name-formatting", "scoreboard-teams", "playerlist-objective", "proxy-support"):
    c[k]["enabled"] = False
rule = "<dark_gray>" + "─" * 24
dot = "  <dark_gray>•  "
c["header-footer"]["designs"] = {
    "default": {
        "header": [banniere.TEXT] + [""] * (banniere.LINES - 1),
        "footer": [
            rule,
            f"<gray>{SC('en ligne')} <white>%online%{dot}<gray>{SC('ping')} <white>%ping% ms",
            f"<#ff9ecf>/jeux <gray>{SC('choisir')}{dot}<#ff9ecf>/party <gray>{SC('groupe')}{dot}<#ff9ecf>/hub <gray>{SC('sortir')}",
            "",
        ],
    }
}
c["placeholder-output-replacements"] = {}
c["conditions"] = {}
W(S / "plugins/TAB/config.yml", D(c))


W(
    ak / "data.yml",
    D({"chat_locked": False})
    + "spawn:\n  ==: org.bukkit.Location\n  world: world\n  x: 0.5\n  y: 101.0\n  z: 9.5\n  pitch: 0.0\n  yaw: 180.0\n",
)
c = A("commands.yml")
c.pop("custom_commands")  # /jeux is a command of the menu plugin
W(ak / "commands.yml", D(c))
m = base("Akropolis", "messages.yml")
for x, y in {
    "<gold><b>Akropolis <reset><dark_gray>||": f"<light_purple><b>{NAME} <reset><dark_gray>|",
    "You are forbidden to use this.": "Tu n'as pas le droit de faire ça.",
    "You must wait <yellow><time>s <red>before doing this again!": "Attends encore <yellow><time>s<red>.",
    "Player visibility disabled.": "Joueurs cachés.",
    "Player visibility enabled.": "Joueurs visibles.",
}.items():
    assert x in m, x
    m = m.replace(x, y)
W(ak / "messages.yml", m)
z = S / "plugins/zMenu"
c = yaml.safe_load(base("zMenu", "config.yml"))
c.update(
    {
        "generate-default-file": False,
        "enable-information-message": False,
        "skip-update-check": True,
        "enable-player-open-inventory-logs": False,
        "cooldown-click-milliseconds": 80,  # its 250 would lose half of what is bought in a hurry
    }
)
W(z / "config.yml", D(c))
# Every window has a background of its own (fenetres.py), sent with the pack
SHEETS = {}


def frame(name, draw, text, hexa):
    """The title of a window; draw(text): its background, drawn once for the windows that share a name."""
    if name not in SHEETS:
        SHEETS[name] = draw(text)
    return fenetres.title(list(SHEETS).index(name), f"<{hexa}><b>{SC(text)}</b>")


def window(name, content):
    W(z / f"inventories/{name}.yml", D(fenetres.dress(content)))


rgb = fenetres.rgb
told = lambda g: ["<gray>" + line for rule in g["rules"] for line in fenetres.lore(rule)]
facts = lambda g: [
    f"<#ff9ecf>◆ <gray>{SC('joueurs')} <white>{SHOWN(g)} à {MOST(g)}"
    if g not in DUELS
    else f"<#ff9ecf>◆ <gray>{SC('équipes')} <white>{', '.join(SIDES(g))}",
    f"<#ff9ecf>◆ <gray>{SC('carte')} <white>{g['map']}"
    if g not in MAPPED
    else f"<#ff9ecf>◆ <gray>{SC('cartes')} <white>{', '.join(o['map'] for o in HALLS(g))}",
]
run = lambda *commands: [{"type": "close"}, {"type": "player_command", "commands": list(commands)}]
given = lambda key, value, how="EQUAL_TO": {
    "requirements": [
        {"type": "placeholder", "placeholder": f"%zmenu_argument_{key}%", "value": str(value), "action": how}
    ]
}
# The compass: a row for each family of games. The data pack opens it, and tells for each game how many
# players it has (n) and what they do (e: 0 nobody, 1 they wait, 2 they play).
ROWS = [(*FAMILIES[f], [g for g in GAMES if g["family"] == f]) for f in FAMILIES]
assert sum(len(r[-1]) for r in ROWS) == len(GAMES)
it = {}
COMPASS = fenetres.compass([len(r[-1]) for r in ROWS])
for (line, high, squares), family, (name, _, color, games) in zip(COMPASS, FAMILIES, ROWS):
    it[f"quartier_{family}"] = {  # its name leads to its quarter of the lobby
        "slots": fenetres.spread((line, 0), fenetres.NAMED, high),
        "item": fenetres.unseen(
            f"<{color}><b>{SC(name)}</b>", ["<gray>Un quartier du hub", "", "<green>Clique pour y aller"]
        ),
        "sound": "UI_BUTTON_CLICK",
        "actions": run(quartiers.ORDER(family)),
    }
    for (row_, column), g in zip(squares, games):
        a, k = g["arena"].lower(), NUMBER[g["id"]]
        ask = lambda what: f"trigger mj_mode set {salles.order(k, what)}"
        play, watch = (ask(salles.OPEN), ask(salles.WATCH)) if g in DUELS else (f"{a} join", f"{a} spectate")
        if g in FEW + ALONE:
            play = f"trigger mj_carte set {k}"
        if g in MAPPED:
            play, watch = (f"trigger mj_carte set {k + what}" for what in (numeros.WINDOW, numeros.BUSIEST))
        for state, now in enumerate(
            (
                "<gray>Personne pour l'instant",
                f"<#8fe08f>● En attente : <white>%zmenu_argument_n{k}%",
                f"<#ffd65c>● En jeu : <white>%zmenu_argument_n{k}%",
            )
        ):
            it[f"{g['id']}_{state}"] = {
                "slot": 9 * row_ + column,
                "view-requirement": given(f"e{k}", state),
                "item": {
                    "material": g["icon"].upper(),
                    "amount": f"%zmenu_argument_n{k}%" if state else 1,
                    "name": f"<{g['hexa']}><b>{SC(g['name'])}</b>",
                    "flags": ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"],
                    "lore": [
                        *told(g),
                        "",
                        *facts(g),
                        now,
                        "",
                        "<green>Clic gauche : "
                        + (
                            "choisir la taille des équipes"
                            if g in DUELS
                            else "choisir la carte"
                            if g in MAPPED
                            else "jouer"
                        ),
                        "<yellow>Clic droit : regarder",
                    ],
                    **({"glow": True} if state else {}),
                },
                "sound": "UI_BUTTON_CLICK",
                "click-requirement": {
                    "jouer": {"clicks": ["LEFT", "SHIFT_LEFT"], "success": run(play)},
                    "voir": {"clicks": ["RIGHT", "SHIFT_RIGHT"], "success": run(watch)},
                },
            }
draw = lambda text: fenetres.games(text, [(n, i, rgb(c), len(games)) for n, i, c, games in ROWS])
window("mj_jeux", {"size": 54, "name": frame("jeux", draw, "choisis ton jeu", "#ffd9ea"), "items": it})
W(
    fn / "jeux.mcfunction",  # as who opens it
    "\n".join(
        line
        for k, g in enumerate(GAMES, 1)
        for line in (
            f"execute store result storage {NS}:jeux a.n{k} int 1 run scoreboard players get #{g['id']}_tout mj_n",
            f"data modify storage {NS}:jeux a.e{k} set value 0",
            f"execute if score #{g['id']}_tout mj_n matches 1.. run data modify storage {NS}:jeux a.e{k} set value 2",
            *(  # somebody waits in one of its rooms
                f"execute if score #{o['id']} mj_n matches 1.. if score #{o['id']}_p mj_n matches ..1"
                f" run data modify storage {NS}:jeux a.e{k} set value 1"
                for o in HALLS(g)
            ),
        )
    )
    + f"\nfunction {NS}:jeux_ouvre with storage {NS}:jeux a\n",
)
W(
    fn / "jeux_ouvre.mcfunction",
    "$zmenu open mj_jeux @s false "
    + " ".join(f"{a}{k}:$({a}{k})" for k in range(1, len(GAMES) + 1) for a in "ne")
    + "\n",
)
# A duel, at its gate: how many a side. The data pack tells how many wait (w) and how many games go on (g).
for g in OPENED:
    k, names = NUMBER[g["id"]], SIDES(g)
    ask = lambda what: run(f"trigger mj_mode set {salles.order(k, what)}")
    places = fenetres.modes_at(len(names))
    it = {
        "infos": {
            "slots": fenetres.spread((0, 3), 3, 2),
            "item": fenetres.unseen(f"<{g['hexa']}><b>{SC(g['name'])}</b>", [*told(g), "", *facts(g)]),
        }
    }
    for size, name, (at, columns) in zip(g["modes"], names, places):
        title = f"<{g['hexa']}><b>{SC(salles.NAMES[size])}</b> <white>{name}"
        text = [
            f"<gray>{'Chacun pour soi' if size == 1 else f'{size} joueurs par équipe'}",
            "",
            f"<#8fe08f>● En attente : <white>%zmenu_argument_w{size}%",
            f"<#ffd65c>● Parties en cours : <white>%zmenu_argument_g{size}%",
            "",
            "<green>Clique pour jouer",
        ]
        *under, last = fenetres.spread(at, columns, 1)
        act = {"sound": "UI_BUTTON_CLICK", "actions": ask(size)}
        it[f"mode_{size}"] = {"slots": under, "item": fenetres.unseen(title, text), **act}
        it[f"mode_{size}_vide"] = {
            "slot": last,
            "view-requirement": given(f"w{size}", 0),
            "item": fenetres.unseen(title, text),
            **act,
        }
        it[f"mode_{size}_attend"] = {  # a lantern is lit: somebody waits there
            "slot": last,
            "view-requirement": given(f"w{size}", 0, "DIFFERENT_STRING"),
            "item": {
                "material": "LANTERN",
                "amount": f"%zmenu_argument_w{size}%",
                "name": title,
                "lore": text,
                "glow": True,
            },
            **act,
        }
    for (at, columns), name, lines, act in (
        (
            fenetres.WATCHED,
            "<yellow><b>" + SC("regarder") + "</b>",
            ["<gray>Suis une partie en volant"],
            ask(salles.WATCH),
        ),
        (
            fenetres.OTHERS,
            "<#c77dff><b>" + SC("tous les jeux") + "</b>",
            ["<gray>Rangés par catégorie"],
            run("jeux"),
        ),
    ):
        it[f"bas_{at[1]}"] = {
            "slots": fenetres.spread(at, columns, 1),
            "item": fenetres.unseen(name, lines),
            "sound": "UI_BUTTON_CLICK",
            "actions": act,
        }
    draw = lambda text: fenetres.modes(text, NEED[g["id"]][0], rgb(g["hexa"]), names)
    window(f"mj_{g['id']}", {"size": 45, "name": frame(g["id"], draw, g["name"], g["hexa"]), "items": it})
# A game with several maps, at its gate: a card for each. The data pack tells who is there (n and e) and, for a
# race, the record of the server, who holds it and the best time of who looks (records.py).
for g in CHOICES:
    halls = HALLS(g)
    draw = lambda text: fenetres.maps(
        text, NEED[g["id"]][0], rgb(g["hexa"]), g["id"], [o["map"] for o in halls]
    )
    places = fenetres.cards(len(halls))
    top = places[0][0]
    it = {
        "infos": {
            "slots": fenetres.spread((0, 3), 3, top),
            "item": fenetres.unseen(f"<{g['hexa']}><b>{SC(g['name'])}</b>", [*told(g), "", *facts(g)]),
        }
    }
    for k, (o, at) in enumerate(zip(halls, places), 1):
        slots = fenetres.spread(at, 3, 2)
        corner = slots[2]  # upper right: a lantern when somebody is there
        times = records.lines(k) if g in RACES else []
        ask = lambda order: run(f"trigger mj_carte set {order}")
        act = {
            "sound": "UI_BUTTON_CLICK",
            "click-requirement": {
                "jouer": {"clicks": ["LEFT", "SHIFT_LEFT"], "success": ask(NUMBER[o["id"]])},
                "voir": {
                    "clicks": ["RIGHT", "SHIFT_RIGHT"],
                    "success": ask(numeros.WATCH + NUMBER[o["id"]]),
                },
            },
        }
        title = f"<{g['hexa']}><b>{SC(o['map'])}</b>"
        for state, (now, lamp) in enumerate(
            (
                ("<gray>Personne pour l'instant", None),
                (f"<#8fe08f>● En attente : <white>%zmenu_argument_n{k}%", "LANTERN"),
                (f"<#ffd65c>● En jeu : <white>%zmenu_argument_n{k}%", "SOUL_LANTERN"),
            )
        ):
            text = [
                *("<gray>" + line for line in fenetres.lore(o["about"])),
                "",
                *times,
                now,
                "",
                "<green>Clic gauche : jouer",
                "<yellow>Clic droit : regarder",
            ]
            when = given(f"e{k}", state)
            it[f"carte_{k}_{state}"] = {
                "slots": [s for s in slots if not lamp or s != corner],
                "view-requirement": when,
                "item": fenetres.unseen(title, text),
                **act,
            }
            if lamp:
                it[f"carte_{k}_{state}_lampe"] = {
                    "slot": corner,
                    "view-requirement": when,
                    "item": {
                        "material": lamp,
                        "amount": f"%zmenu_argument_n{k}%",
                        "name": title,
                        "lore": text,
                        "glow": True,
                    },
                    **act,
                }
    row = places[-1][0] + 2
    for column, name, lines, act in (
        (
            0,
            "<green><b>" + SC("au hasard") + "</b>",
            ["<gray>Une carte où personne ne joue"],
            run(f"trigger mj_carte set {numeros.ANY + NUMBER[g['id']]}"),
        ),
        (5, "<#c77dff><b>" + SC("tous les jeux") + "</b>", ["<gray>Rangés par catégorie"], run("jeux")),
    ):
        it[f"bas_{column}"] = {
            "slots": fenetres.spread((row, column), 4, 1),
            "item": fenetres.unseen(name, lines),
            "sound": "UI_BUTTON_CLICK",
            "actions": act,
        }
    window(
        f"mj_{g['id']}",
        {"size": 9 * (row + 1), "name": frame(g["id"], draw, g["name"], g["hexa"]), "items": it},
    )
# One game, at its gate
for g in GAMES:
    if g in DUELS or g in MAPPED:
        continue
    a = g["arena"].lower()
    press = lambda key, name, lines, command: {
        "slots": fenetres.spread(fenetres.GATE[key], 3, 2),
        "item": fenetres.unseen(name, lines),
        "sound": "UI_BUTTON_CLICK",
        "actions": run(command),
    }
    draw = lambda text: fenetres.gate(
        text, NEED[g["id"]][0], rgb(g["hexa"]), f"{SHOWN(g)} à {MOST(g)} joueurs", g["map"]
    )
    window(
        f"mj_{g['id']}",
        {
            "size": 45,
            "name": frame(g["id"], draw, g["name"], g["hexa"]),
            "items": {
                "infos": {
                    "slots": fenetres.spread((0, 3), 3, 2),
                    "item": fenetres.unseen(
                        f"<{g['hexa']}><b>{SC(g['name'])}</b>",
                        [*told(g), "", *facts(g)],
                    ),
                },
                "jouer": press(
                    "jouer",
                    "<green><b>" + SC("jouer") + "</b>",
                    [
                        f"<gray>Départ {GATHER(g)} secondes après",
                        "<gray>le premier joueur" if LEAST(g) == 1 else "<gray>le deuxième joueur",
                    ],
                    f"trigger mj_carte set {NUMBER[g['id']]}",
                ),
                "voir": press(
                    "voir",
                    "<yellow><b>" + SC("regarder") + "</b>",
                    [f"<gray>Suis la partie {'en volant' if g in FLYING else 'depuis le balcon'}"],
                    f"{a} spectate",
                ),
                "autres": press(
                    "autres",
                    "<#c77dff><b>" + SC("tous les jeux") + "</b>",
                    ["<gray>Rangés par catégorie"],
                    "jeux",
                ),
            },
        },
    )
# Hide and Seek: the objects one can turn into, and the sounds one can make
for g in HIDE:
    for file, title, lore, order, found, extra in (
        (
            "deguise" + hide_own(g),
            "choisis ton objet",
            "Clique pour te déguiser",
            "mj_choix",
            [(block.split("[")[0], name.split(" ", 1)[1].capitalize()) for block, name in g["props"]],
            {"sound": "UI_BUTTON_CLICK"},
        ),
        # no click on top of the sound itself; the same sounds everywhere
        ("bruit", "fais du bruit", "Clique pour te faire entendre", "mj_son", [s[:2] for s in SOUNDS], {}),
    ):
        rows = 2 + -(-len(found) // 9)  # whole rows of nine under the moon, petals below
        it = {}
        for k, (icon, name) in enumerate(found, 1):
            it[f"objet_{k}"] = {
                "slot": 8 + k,
                "item": {
                    "material": icon.upper(),
                    "name": f"<{g['hexa']}><b>{name}</b>",
                    "flags": ["HIDE_ADDITIONAL_TOOLTIP"],  # how long the firework flies
                    "lore": ["", f"<gray>{lore}"],
                },
                **extra,
                "actions": [
                    {"type": "close"},
                    {"type": "player_command", "commands": [f"trigger {order} set {k}"]},
                ],
            }
        places = [divmod(9 + k, 9) for k in range(len(found))]
        draw = lambda text: fenetres.grid(text, rows, places, rgb(g["hexa"]), NEED[BASE_OF(g)][0])
        same = f"objets_{len(found)}" if file != "bruit" else file  # one drawing for all the maps
        window(f"mj_{file}", {"size": 9 * rows, "name": frame(same, draw, title, g["hexa"]), "items": it})
# Loup-garou: the heads of the players one can choose. The data pack gives the names when it opens the
# window (« j1:Bob j2:- »), so each player sees their own list; « - »: nobody at this place.
for g in LOUP:
    SEATS_AT = [r * 9 + c for r in (1, 2, 3) for c in range(1, 8)][:20]
    shown = lambda key: {
        "requirements": [
            {
                "type": "placeholder",
                "placeholder": f"%zmenu_argument_{key}%",
                "value": "-",
                "action": "DIFFERENT_STRING",
            }
        ]
    }
    order = lambda value: [
        {"type": "close"},
        {"type": "player_command", "commands": [f"trigger mj_lg_choix set {value}"]},
    ]

    def night(name, title, it):
        places = sorted({divmod(button["slot"], 9) for button in it.values()})
        draw = lambda text: fenetres.grid(text, 5, places, rgb(g["hexa"]), NEED[g["id"]][0])
        window(
            f"mj_lg_{name}", {"size": 45, "name": frame(f"lg_{name}", draw, title, g["hexa"]), "items": it}
        )

    for name, title, lore, blank in LOUP_MENUS:
        it = {}
        for k, at in enumerate(SEATS_AT, 1):
            it[f"joueur_{k}"] = {
                "slot": at,
                "view-requirement": shown(f"j{k}"),
                "item": {
                    "playerHead": f"%zmenu_argument_j{k}%",
                    "name": f"<{g['hexa']}><b>%zmenu_argument_j{k}%</b>",
                    "lore": ["", f"<gray>{lore}"],
                },
                "sound": "UI_BUTTON_CLICK",
                "actions": order(k),
            }
        if blank:
            it["rien"] = {
                "slot": 40,
                "item": {"material": "PAPER", "name": f"<white><b>{blank}</b>"},
                "sound": "UI_BUTTON_CLICK",
                "actions": order(NOTHING),
            }
        night(name, title, it)
    it = {}
    it["sauver"] = {
        "slot": 20,
        "view-requirement": shown("v"),
        "item": {
            "playerHead": "%zmenu_argument_v%",
            "name": "<green><b>Sauver %zmenu_argument_v%</b>",
            "lore": ["", "<gray>Les loups l'ont choisi cette nuit", "<gray>Une seule potion pour la partie"],
        },
        "sound": "UI_BUTTON_CLICK",
        "actions": order(SAVE),
    }
    it["tuer"] = {
        "slot": 22,
        "view-requirement": shown("m"),
        "item": {
            "material": "WITHER_ROSE",
            "name": "<red><b>Empoisonner quelqu'un</b>",
            "lore": ["", "<gray>Une seule potion pour la partie"],
        },
        "sound": "UI_BUTTON_CLICK",
        "actions": order(POISON),
    }
    it["rien"] = {
        "slot": 24,
        "item": {"material": "PAPER", "name": "<white><b>Ne rien faire</b>"},
        "sound": "UI_BUTTON_CLICK",
        "actions": order(NOTHING),
    }
    night("sorciere", "tes potions", it)
    # The pack talks with /loup. The text goes to a storage, never into a command of ours: when it holds a
    # quote, the game refuses the line, and the data pack finds nothing to repeat.
    W(
        z / "commands/loup.yml",
        D(
            {
                "commands": {
                    "loup": {
                        "command": "loup",
                        "arguments": [{"name": "message", "type": "string"}],
                        "actions": [
                            {
                                "type": "console_command",
                                "commands": [
                                    f"data remove storage {NS}:loup dit",
                                    f'data modify storage {NS}:loup dit set value "%message%"',
                                    f"execute as %player% at @s run function {NS}:{g['id']}/dit",
                                ],
                            }
                        ],
                    }
                }
            }
        ),
    )
# Duels: the team one wishes for. The data pack gives how many chose each of them when it opens the window.
for g in OPENED:
    teams = duels.TEAMS[: len(g["bases"])]
    wish = lambda value: [
        {"type": "close"},
        {"type": "player_command", "commands": [f"trigger mj_eq_v set {value}"]},
    ]
    press = lambda at, columns, rows, name, lines, value: {
        "slots": fenetres.spread(at, columns, rows),
        "item": fenetres.unseen(name, lines),
        **({"sound": "UI_BUTTON_CLICK", "actions": wish(value)} if value else {}),
    }
    row, chance = fenetres.CHANCE
    it = {
        "hasard": press(
            (row, chance[0]),
            len(chance),
            1,
            "<white><b>" + SC("au hasard") + "</b>",
            ["<gray>Le jeu complète les équipes"],
            9,
        ),
    }
    for t, columns in zip(teams, fenetres.banners(len(teams))):
        it[t.key] = press(
            (0, columns[0]),
            len(columns),
            2,
            f"<{t.hexa}><b>" + SC(f"équipe {t.name}") + "</b>",
            [f"<gray>Déjà choisie par <white>%zmenu_argument_c{t.n}%", "", "<green>Clique pour choisir"],
            t.n,
        )
    draw = lambda text: fenetres.teams(text, [(t.name, rgb(t.hexa)) for t in teams])
    window(
        f"mj_equipe_{g['id']}",
        {
            "size": 27,
            "name": frame(f"equipes_{len(teams)}", draw, "choisis ton équipe", "#ffd9ea"),
            "items": it,
        },
    )
    for name, content in (WINDOWS[g["id"]] or (lambda frame: {}))(frame).items():
        window(name, content)
for g in PALACE:
    for name, content in WINDOWS[g["id"]](frame).items():
        window(name, content)
for name, content in fondateur.windows(
    NS,
    frame,
    SC,
    [
        SimpleNamespace(number=NUMBER[g["id"]], id=g["id"], name=g["name"], icon=g["icon"], hexa=g["hexa"])
        for g in GAMES
    ],
).items():
    window(f"mj_{name}", content)
W(z / "commands/fondateur.yml", D({"commands": fondateur.commands(NS)}))
for name, content in profil.windows(frame, SC, PROFILES).items():
    window(f"mj_{name}", content)
W(z / "commands/profil.yml", D({"commands": profil.commands(NS)}))
W(z / "commands/devine.yml", D({"commands": {"devine": toile.command(NS)}}))
W(z / "commands/groupe.yml", D({"commands": {"party": groupes.command(NS)}}))
# The compass, and the way back to the lobby for who lost the bed that leads there
W(
    z / "commands/hub.yml",
    D(
        {
            "commands": {
                "hub": {
                    "command": "hub",
                    "aliases": ["lobby"],
                    "actions": [
                        {
                            "type": "console_command",
                            "commands": [f"execute as %player% run function {NS}:rejouer/quitte"],
                        },
                        {"type": "player_command", "commands": [f"{GAMES[0]['arena'].lower()} leave"]},
                    ],
                },
                "jeux": {
                    "command": "jeux",
                    "aliases": ["menu"],
                    "actions": [
                        {
                            "type": "console_command",
                            "commands": [f"execute as %player% at @s run function {NS}:jeux"],
                        }
                    ],
                },
                "rejouer": rejouer.command(NS),
            }
        }
    ),
)
# The requirement always fails, so no window opens: closes the one that is open
W(
    z / "inventories/mj_lg_ferme.yml",
    D(
        {
            "size": 9,
            "name": " ",
            "open-requirement": {
                "requirements": [{"type": "permission", "permission": "minijeux.jamais"}],
                "deny": [{"type": "close"}],
            },
            "items": {},
        }
    ),
)
# Runs a command as the player, the same way
for name, command in [("quitter", f"{GAMES[0]['arena'].lower()} leave")] + [
    (f"{name}_{g['id']}", f"{g['arena'].lower()} {order}")
    for g in ALL
    for name, order in (("entrer", "join"), ("voir", "spectate"), ("lancer", "advance"))
]:
    W(
        z / f"inventories/mj_{name}.yml",
        D(
            {
                "size": 9,
                "name": " ",
                "open-requirement": {
                    "requirements": [{"type": "permission", "permission": "minijeux.jamais"}],
                    "deny": [{"type": "player_command", "commands": [command]}],
                },
                "items": {},
            }
        ),
    )
print("commandes", stats, "morceaux", len(parts))
W(S / "spigot.yml", "advancements:\n  disabled:\n  - minecraft\n")  # no recipe popups; ours (minijeux:*) stay


# ---------------------------------------------------------------- the bundle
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


patches = []
for path, (plugin, member, old) in BASE.items():
    f = S / path
    put, gone = changes(old, yaml.safe_load(f.read_text("utf-8")))
    f.unlink()
    patches.append(
        {"path": path, "project_id": PLUGINS[plugin][0], "member": member, "set": put, "remove": gone}
    )
raw_pack = S.parent / f"{S.name}.zip"
h = hud.build(
    raw_pack,
    fenetres.files(SHEETS)
    | armurerie.files()
    | trousse.files()
    | ombres.files(fenetres.light)
    | personnages.files()
    | avis.files()
    | banniere.files(NAME)
    | couronne.files()
    | fantome.files()
    | monstres.files(fenetres.light)
    | sons.files()
    | visages.files()
    | glace.files()
    | voltige.files(fenetres.light)
    | mobilier.files(fenetres.light, [colour for *_, colour in navire.COLOURS])
    | epreuves.files(fenetres.light)
    | annonces.files(fenetres.light),
)
PACKS.mkdir(exist_ok=True)
name = f"minijeux-{h[:8]}.zip"
shutil.move(raw_pack, PACKS / name)
manifest = {
    "revision": REVISION,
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
            {"text": "Affichage des mini-jeux : petit pack de textures, moins de 3,5 Mo."}
        ),
    },
}
# A plan belongs to the world where it is made: cancelled from another one, « back to the lobby in 8 seconds » still
# came true, for the players of the next game. What is ever cancelled is always planned, and cancelled, in the same one.
CANCELLED = re.compile(
    rf"(?<!overworld run )schedule (?=(?:function|clear) {NS}:(?:[\w$()]+/(?:sortie|fete)|construire|soiree/entrer_\w+)\b)"
)
planned = lambda t: CANCELLED.sub("execute in minecraft:overworld run schedule ", t)

BUNDLE.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(BUNDLE, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
    entry = lambda n, data: out.writestr(
        zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED, 9
    )
    entry("manifest.json", J(manifest))
    files = [f for f in sorted(S.rglob("*")) if f.is_file()]
    with ThreadPoolExecutor(16) as pool:  # Windows checks each of the 7,000 files when it is read
        content = dict(zip((f.relative_to(S).as_posix() for f in files), pool.map(Path.read_bytes, files)))
    # What the rooms and the maps of a game have in common is written once (partage.py)
    ours = fn.relative_to(S).as_posix() + "/"
    text = lambda name: content[name].decode("utf-8")
    written = {
        name: name.removeprefix(ours).removesuffix(".mcfunction")
        for name in content
        if name.startswith(ours) and name.endswith(".mcfunction")
    }
    shared = partage.share(
        {short: planned(text(name)) for name, short in written.items()},
        {some[0]: some for g in GAMES for some in partage.groups([o["id"] for o in HALLS(g)])},
        [J(manifest), *(text(name) for name in content if name.endswith((".json", ".yml")))],
    )
    content = {name: data for name, data in content.items() if name not in written} | {
        f"{ours}{short}.mcfunction": one.encode("utf-8") for short, one in shared.items()
    }
    for path, data in sorted(content.items()):
        entry("files/" + path, data)
shutil.rmtree(S)
count = lambda texts: sum(one.count("\n") for one in texts)
print("lignes", count(shared.values()))
print("bundle", BUNDLE.stat().st_size, "octets, pack", name)
