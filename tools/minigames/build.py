"""Build what MineControl installs on a minigames server, from one list of games.

    uv run --project ../../backend python build.py <folder with the four plugin jars>

Writes ``minigames.zip`` (data pack, plugin settings, manifest) for the backend
and the players' resource pack. The plugins are never copied: the manifest only
holds the values that differ from the settings inside their jars.
"""

import json
import shutil
import sys
import tempfile
import uuid
import zipfile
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
}
BASE = {}


def base(plugin, member):
    """A settings file as the plugin ships it, remembered to store only our changes."""
    jar = next(j for j in JARS.glob("*.jar") if j.name.lower().startswith(plugin.lower()))
    text = zipfile.ZipFile(jar).read(member).decode("utf-8")
    BASE[f"plugins/{plugin}/{member}"] = (plugin, member, yaml.safe_load(text))
    return text


from arenas import GAMES, G
from arenas import arena as build_arena
from batir import rules as build_rules
from batir import when as build_when
from bassin import bassin as build_bassin
from hameau import hameau as build_hameau
from hide import SOUNDS
from hide import rules as hide_rules
from hide import when as hide_when
from jardins import jardins as build_jardins
from jump import jump as build_jump
from hub import PAG, POOL, RP, SPOTS7, STANDS, TEA, hub
from murder import rules as murder_rules
from murder import when as murder_when
from loup import MENUS as LOUP_MENUS
from loup import NOTHING, POISON, SAVE
from loup import SIX as LOUP_PLAYERS
from loup import rules as loup_rules
from loup import when as loup_when
from plongeon import rules as dac_rules
from plongeon import when as dac_when
from puits import puits as build_puits
from ryokan import ryokan as build_ryokan
from village import PROPS
from village import village as build_village

DRAW = {"course": build_jump, "hide": build_village, "murder": build_ryokan, "loup": build_hameau}
DRAW |= {"build": build_jardins, "dac": build_bassin, "dropper": build_puits}
ARENAS = {
    g["id"]: DRAW.get(g["id"], DRAW.get(g["game"], build_arena))(g) for g in GAMES
}  # also sets the balcony spot
LEAST = lambda g: g.get("least", 2)  # players needed to start
SHOWN = lambda g: g.get("players", LEAST(g))  # below, some games only let visit
RACES = [g for g in GAMES if g["game"] == "course"]
HIDE = [g for g in GAMES if g["game"] == "hide"]
MURDER = [g for g in GAMES if g["game"] == "murder"]
LOUP = [g for g in GAMES if g["game"] == "loup"]
BUILD = [g for g in GAMES if g["game"] == "build"]
DAC = [g for g in GAMES if g["game"] == "dac"]
WELLS = [g for g in RACES if "water" in g]  # races downwards: into the water, not onto a summit
FLYING = MURDER + LOUP + BUILD + WELLS  # who watches flies: walls would hide everything from the balcony
LATE_JOIN = HIDE + MURDER + LOUP + BUILD + DAC  # their rules say what a late player does
AREA = lambda g: max(70, g["half"])  # from the middle of an arena, what belongs to it
OWN = RACES + LATE_JOIN  # our own rules: the arena only knows who is in, and ends when it is empty
HUB, SPOTS = hub(GAMES)
DIM = NS + ":arenes"
WORLD = "world_" + NS + "_arenes"
SPAWN = "0.5 101 9.5"
SLOTS = 20
NAME, KANJI = "Hanami", "花見"  # the lobby's name, wherever players read it
MAP = 11  # raise it when the drawn map changes
COURSE = 3  # the MAP that last changed the Jump: its records start again
WELLS_MAP = 11  # the same for the wells of the Dropper
REVISION = 14  # raise it with every change: MineControl then offers to update older servers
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
    number = GAMES.index(g) + 1  # where a player is: 0 the hub, 1.. a game, 101.. its balcony
    return {
        "name": g["arena"],
        "mode": "Spleef",
        "type": "Match",
        "team-options": {
            "named-teams": False,
            "team-size": 1,
            "team-amount": f"{LEAST(g)}+",
            "team-selection": "none",
        },
        "modules": ["scoreboards"],
        "lives": {"enabled": False},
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
                *place(100 + number),
                # walls hide everything from the balcony
                *(
                    [console(f"execute as %player% at @s run function {NS}:{g['id']}/regarde")]
                    if g in FLYING
                    else []
                ),
            ],
            "on-leave": [*rank("fin"), *place(0), "clear-effects", "restore{types=all}"],
            "on-death": [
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
            "waiting": {"allow-join": True, "next-phase": "countdown", "events": {"on-start": [phase(0)]}},
            "countdown": {
                "allow-join": True,
                "allow-spectate": True,
                "revert-phase": True,
                "next-phase": "ingame",
                "countdown-time": "20s",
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
                "duration": "5s",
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


LOOK_FROM = lambda g: {"course": (180, 0), "hide": (180, 25), "murder": (180, 15)}.get(
    g["game"], (180, 25) if g in OWN else (0, 35)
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
for g in GAMES:
    W(sp / f"arenas/{g['id']}.yml", D(arena(g)))
    W(ba / f"maps/{g['arena'].lower()}/{g['map'].lower()}.yml", D(gmap(g)))
c = yaml.safe_load(base("BattleArena", "config.yml"))
c["events"] = {}
W(ba / "config.yml", D(c))
c = yaml.safe_load(base("ArenaSpleef", "config.yml"))
c["projectiles-break-blocks"] = True  # only the snow of the arena: the plugin checks it
W(sp / "config.yml", D(c))
FR = {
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
    for g in GAMES
    for n in ("join", "join.map", "leave", "spectate")
}
nodes["minijeux.jamais"] = {"description": "Never granted: lets a menu act without opening", "default": False}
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
            "type": "minecraft:overworld",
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
fn = pack / f"data/{NS}/function"
# The way out: no window. A right click starts a 3 second countdown, another one cancels it.
# The trigger fires on every tick while the button is held, so only a click after a pause counts.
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
L = ["scoreboard players remove @s mj_retour 1"]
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
SEEN_FROM = [*enumerate(GAMES, 1), *((101 + GAMES.index(g), g) for g in FLYING)]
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
W(
    fn / "spectre/rappel.mcfunction",
    "".join(f"execute if score @s mj_lieu matches {n} run tp @s {BALCONY(g)}\n" for n, g in SEEN_FROM),
)
L = [
    *[
        f"execute if score @s mj_lieu matches {n} unless entity"
        f" @s[x={g['x'] - w},y=30,z={-w},dx={2 * w},dy=250,dz={2 * w}] run function {NS}:spectre/rappel"
        for n, g in SEEN_FROM
        for w in (AREA(g),)
    ],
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

SOLIDLESS = (
    "lantern",
    "iron_chain",
    "bamboo",
    "firefly",
    "light[",
    "lily_pad",
    "pink_carpet",
    "lightning_rod",
    "water",
    "lava",
    "pink_petals",
    "short_grass",
    "allium",
    "lily",
    "azure",
    "end_rod",
    "barrier",
)
FULL = set(json.load((HERE / "solid.json").open()))  # blocks that fill their whole cube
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
    clear = lambda b: b.split("[")[0].split("{")[0] not in FULL
    hid = lambda x, y, z: all(
        (n in B and not clear(B[n]))
        for n in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1))
    )
    C = {k: (base if not clear(b) and hid(*k) else b) for k, b in B.items()}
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
            f"setblock {x} {y} {z} {b}"
            if (x, y, z) == (x2, y2, z2)
            else f"fill {x} {y} {z} {x2} {y2} {z2} {b}"
        )
    out[3].sort(key=lambda c: -int(c.split()[2]))  # vines hang from the block above
    return out[0] + out[1] + out[2] + out[3]


parts = []
stats = {}


def emit(name, L, dim):
    stats[name] = len(L)
    for i in range(0, len(L), 4000):
        n = f"pose/{name}_{i // 4000}"
        W(fn / f"{n}.mcfunction", "\n".join(L[i : i + 4000]) + "\n")
        parts.append((n, dim))


# The lobby is drawn over the old one: what grew where the stands are must go
emit(
    "vide_hub",
    [f"fill {x} {G + 1} {z} {x} {G + 13} {z} air" for x, z in sorted({(x, z) for x, _, z in STANDS})],
    "minecraft:overworld",
)
emit("hub", commands(HUB, "stone"), "minecraft:overworld")
for g in OWN:  # a drawing that changed: the old one must go, from the top so that no water is left falling
    cx, w = g["x"], g["half"]
    top = max(y for _, y, _ in ARENAS[g["id"]]) + 12
    emit(
        f"vide_{g['id']}",
        [
            f"fill {x} {y - 3} {z} {min(x + 63, cx + w)} {y} {min(z + 63, w)} air"
            for y in range(top, 45, -4)
            for x in range(cx - w, cx + w + 1, 64)
            for z in range(-w, w + 1, 64)
        ],
        DIM,
    )
for g in GAMES:
    emit(g["id"], commands(ARENAS[g["id"]], g["rock"][0][0]) + g.get("copy", []), DIM)
FRAGILE = (
    "candle",
    "red_carpet",
    "purple_carpet",
    "yellow_carpet",
    "moss_carpet",
    "lime_carpet",
    "cave_vines",
    "hanging_roots",
    "amethyst_cluster",
    "potted",
    "flower_pot",
    "decorated_pot",
    "bell",
    "red_wall_banner",
    "pink_tulip",
    "white_tulip",
    "fern",
    "azalea",
    "flowering_azalea",
    "campfire",
    "lantern",
    "iron_chain",
    "bamboo",
    "lily_pad",
    "pink_carpet",
    "pink_petals",
    "lightning_rod",
    "short_grass",
    "allium",
    "lily",
    "azure",
    "firefly",
    "dark_oak_fence",
    "mangrove_fence",
    "andesite_wall",
)


def verify(B, dim):
    return [
        f"execute in {dim} unless block {x} {y} {z} {b} run say MANQUE {x} {y} {z} {b}"
        for (x, y, z), b in sorted(B.items())
        if b.startswith(FRAGILE)
    ]


V = verify(HUB, "minecraft:overworld")
STEP = 1
W(fn / "verif.mcfunction", "\n".join(V + [f"say VERIF {len(V)} blocs"]) + "\n")
T = "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[%sf,%sf,%sf]}"
deco = ["kill @e[tag=mj_deco]", "kill @e[type=armor_stand]", "kill @e[type=item]", "clear @a lantern"]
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
for (x, z), g in zip(SPOTS, GAMES):
    deco += [
        f"summon item_display {x + 0.5} {G + 2.9} {z + 0.5} "
        + '{Tags:[mj_deco,mj_spin],teleport_duration:2,item:{id:"minecraft:'
        + g["icon"]
        + '",count:1},'
        + T % (1.5, 1.5, 1.5)
        + "}",
        f"summon interaction {x + 0.5} {G + 1} {z + 0.5} "
        + "{Tags:[mj_deco,mj_"
        + g["id"]
        + "],width:3.2f,height:4f,response:1b}",
        TXT(
            x + 0.5,
            G + (10.6 if (x, z, 0) in SPOTS7 or (x, z, 1) in SPOTS7 or (x, z, 3) in SPOTS7 else 10.2),
            z + 0.5,
            3,
            [{"text": SC(g["name"]), "color": g["color"], "bold": True}],
            "mj_deco,mj_titre_" + g["id"],
        ),
    ]
for x, z, _ in SPOTS7:
    if (x, z) not in SPOTS:
        deco.append(
            TXT(x + 0.5, G + 10.4, z + 0.5, 2.2, [{"text": SC("bientôt"), "color": "gray", "bold": True}])
        )
deco += [
    TXT(
        0.5,
        G + 15.5,
        -21.5,
        4.5,
        [
            {"text": f"✿ {SC(NAME)} {KANJI} ✿\n", "bold": True, "color": "#ff9ecf"},
            {"text": SC("ouvre ta boussole"), "color": "white", "bold": False},
        ],
    )
]

for g in MURDER:  # the bookcases one walks through: a picture where the wall has a hole
    deco += [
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
    deco.append(f"execute in {DIM} unless entity @e[type=text_display,tag={tag}] run {text}")


# characters: still, silent, cannot be hurt
def npc(x, y, z, yaw, name, sub, col, item):
    a = lambda p, extra="": (
        f'{p}:{{id:"minecraft:{item[p]}",count:1'
        + (f',components:{{"minecraft:dyed_color":{col}}}' if item[p].startswith("leather") else "")
        + "}"
    )
    return (
        f"summon mannequin {x} {y} {z} "
        + "{Tags:[mj_deco],immovable:1b,Invulnerable:1b,Silent:1b,NoGravity:1b,Rotation:[%sf,0f],CustomName:%s,CustomNameVisible:1b,description:%s,equipment:{%s}}"
        % (
            yaw,
            SNBT({"text": name, "color": "#ff9ecf", "bold": True}),
            SNBT({"text": sub, "color": "gray"}),
            ",".join(a(p) for p in item),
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
        9180224,
        {
            "chest": "leather_chestplate",
            "legs": "leather_leggings",
            "feet": "leather_boots",
            "head": "iron_helmet",
            "mainhand": "iron_spear",
        },
    ),
    npc(
        TEA[0] + 3.5,
        G + 2,
        TEA[1] + 2.5,
        90,
        "Marchande",
        "Maison de thé",
        15961002,
        {
            "chest": "leather_chestplate",
            "legs": "leather_leggings",
            "feet": "leather_boots",
            "mainhand": "flower_pot",
        },
    ),
    npc(
        px + 2.5,
        F0 + 3 * PITCH + 1,
        pz - 3.5,
        0,
        "Maître du dojo",
        "Le dernier debout gagne",
        1908001,
        {
            "chest": "leather_chestplate",
            "legs": "leather_leggings",
            "feet": "leather_boots",
            "mainhand": "iron_sword",
        },
    ),
]
for z, k in ((-1, "iron"), (2, "golden")):
    deco.append(
        f"summon armor_stand {px + 6.5} {F0 + 3 * PITCH + 1} {pz + z + 0.5 - 0.5} "
        + "{Tags:[mj_deco],Rotation:[90f,0f],Marker:1b,Invulnerable:1b,NoGravity:1b,DisabledSlots:4144959,equipment:{%s}}"
        % ",".join(
            f'{p}:{{id:"minecraft:{k}_{n}",count:1}}'
            for p, n in (("head", "helmet"), ("chest", "chestplate"), ("legs", "leggings"), ("feet", "boots"))
        )
    )
deco += [
    TXT(
        px - 3.5,
        F0 + 2 * PITCH + 5.2,
        pz + 6.8 - 0.0,
        0.8,
        [
            {"text": SC("classements") + "\n", "color": "#ffd166", "bold": True},
            {"text": SC("bientôt ici"), "color": "gray", "bold": False},
        ],
    ).replace("billboard:vertical", "billboard:fixed,Rotation:[180f,0f]")
]
# secrets: a place to step in, counted once per player
SECRETS = {
    "sanctuaire": (px + 2, F0 + 4 * PITCH + 1, pz, "Le petit sanctuaire"),
    "cascade": (-77, G + 8, 2, "La source cachée"),
    "bambous": (-47, G + 1, 17, "La clairière aux bambous"),
    "cloche": (-66, G + 5, 46, "La cloche du soir"),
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
W(fn / "deco.mcfunction", "\n".join(deco) + "\n")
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
load = (
    [f"execute in {d} run gamerule {k} {v}" for d in ("minecraft:overworld", DIM) for k, v in RULES.items()]
    + ["forceload add -100 -105 90 65"]
    + [
        f"execute in {DIM} run forceload add {g['x'] - w} {-w} {g['x'] + w} {w}"
        for g in GAMES
        for w in (max(40, g["half"]),)
    ]
)
load += [
    "time set 13000",
    f"execute in {DIM} run time set 13000",  # each dimension has its own clock
    "weather clear",
    "setworldspawn 0 101 9 180 0",
    f"schedule function {NS}:pose 100t",
]
W(fn / "construire.mcfunction", "\n".join(load) + "\n")
# One slice every few ticks: the game stops a chain at 65536 commands
for i, (n, d) in enumerate(parts):
    W(
        fn / f"etape/{i}.mcfunction",
        f"execute in {d} run function {NS}:{n}\nschedule function {NS}:"
        + (f"etape/{i + 1}" if i + 1 < len(parts) else "fini")
        + " 3t\n",
    )
W(fn / "pose.mcfunction", f"function {NS}:etape/0\n")
for name, best in (("records", "mj_record"), ("puits", "mj_record_puits")):
    W(
        fn / f"oublie_{name}.mcfunction",  # another course: the old times mean nothing
        f"scoreboard players reset * {best}\n"
        + "".join(
            f"scoreboard players reset #{g['id']}_record mj_n\n"
            f"execute in {DIM} run kill @e[type=text_display,tag=mj_record_{g['id']}]\n"
            for g in RACES
            if g.get("best", "mj_record") == best
        ),
    )
W(
    fn / "fini.mcfunction",
    f"execute unless score #carte mj_n matches {COURSE}.. run function {NS}:oublie_records\n"
    f"execute unless score #carte mj_n matches {WELLS_MAP}.. run function {NS}:oublie_puits\n"
    f"scoreboard players set #carte mj_n {MAP}\nfunction {NS}:deco\nfunction {NS}:charge\nsay MINIJEUX: carte construite\n",
)
# Our own model: a red bed nobody else sees in the hand, which would give an invisible player away
BED = 'paper[item_model="minijeux:lit",custom_name={text:"Quitter la partie",color:"red",italic:false},lore=[{text:"Clic droit : retour au hub en 3 secondes",color:"gray",italic:false}],custom_data={mj:"quitter"},max_stack_size=1,consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}]'
OUT = 'paper[custom_data~{mj:"quitter"}]'
tick = [
    "# Hub: bring back who falls, turn the icons, open the game window",
    f"execute in minecraft:overworld as @a[x=-150,y=-64,z=-150,dx=300,dy=140,dz=300] run tp @s {SPAWN} 180 0",
    "execute as @e[type=item_display,tag=mj_spin] at @s run tp @s ~ ~ ~ ~3 ~",
]
for g in GAMES:
    e = f"@e[type=interaction,tag=mj_{g['id']}]"
    go = f'run function {NS}:menu {{menu:"mj_{g["id"]}"}}'
    tick += [
        f"execute as {e} if data entity @s interaction on target {go}",
        f"execute as {e} if data entity @s attack on attacker {go}",
        f"execute as {e} if data entity @s interaction run data remove entity @s interaction",
        f"execute as {e} if data entity @s attack run data remove entity @s attack",
    ]
W(fn / "menu.mcfunction", "$zmenu open $(menu) @s false\n")
tnt = next(g for g in GAMES if g["game"] == "decay")
X, H2 = tnt["x"], tnt["half"]
BOX = f"x={X - H2 - 1},y=77,z={-H2 - 1},dx={2 * H2 + 2},dy=40,dz={2 * H2 + 2}"
tick += [
    "# TNT Run: the block under the feet lights up, then goes",
    f"execute in {DIM} as @a[{BOX},gamemode=survival] at @s run function {NS}:tnt/joueur",
    "scoreboard players reset @a[gamemode=!survival] mj_depart",
    "execute as @e[type=marker,tag=mj_tnt] at @s run function minijeux:tnt/bloc",
]
# Spleef: a horn that looks like a shovel, so that a right click throws a snowball. It is no tool: digging
# with it does not count as a use, only a click does (mj_tir).
SNOW = 1  # seconds between two snowballs
tick += [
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
    f'use_cooldown={{seconds:{SNOW}f,cooldown_group:"{NS}:pelle"}},'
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
    "playsound entity.snowball.throw master @a[tag=mj_spleef] ~ ~ ~ 0.6 1\n",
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
    f"execute in {DIM} as @a[distance=0..] unless items entity @s hotbar.8 {OUT} run item replace entity @s hotbar.8 with {BED}"
]
tick += [
    "# Spectators stay around their arena: the game itself can take them to the lobby, through a player's eyes",
    f"execute in minecraft:overworld as @a[distance=0..,{WATCH}] in {DIM} run function {NS}:spectre/rappel",
    f"execute in {DIM} as @a[distance=0..,{WATCH}] at @s run function {NS}:spectre/tick",
]
for g in GAMES:
    x, y, z = g["wait"]
    w = AREA(g)
    tick += [
        f"execute in {DIM} as @a[x={g['x'] - w},y=-64,z={-w},dx={2 * w},dy=380,dz={2 * w},tag=!mj_{g['id']}] run function {NS}:entre/{g['id']}"
    ]
    W(
        fn / f"entre/{g['id']}.mcfunction",
        "\n".join(
            [f"tag @s remove mj_{o['id']}" for o in GAMES]
            + [f"tag @s add mj_{g['id']}", "spawnpoint @s {} {} {} {} {}".format(x, y, z, *LOOK_FROM(g))]
        )
        + "\n",
    )
    tick += [f"execute in minecraft:overworld as @a[distance=0..,tag=mj_{g['id']}] run function {NS}:sort"]
W(
    fn / "sort.mcfunction",
    "\n".join(
        [f"execute if entity @s[tag=mj_{g['id']}] run function {NS}:{g['id']}/sort" for g in LATE_JOIN]
        + [f"tag @s remove mj_{g['id']}" for g in GAMES]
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
]
charge = [
    "scoreboard objectives add mj_depart dummy",
    "scoreboard objectives add mj_secret dummy",
    "scoreboard objectives add mj_clic dummy",
    "scoreboard objectives add mj_retour dummy",
    "scoreboard objectives add mj_tenu dummy",
    "scoreboard objectives add mj_n dummy",
    "scoreboard objectives add mj_rang dummy",
    "scoreboard objectives add mj_lieu dummy",
    # Operators would read every order MineControl gives; the console still shows them
    *(f"execute in {d} run gamerule send_command_feedback false" for d in ("minecraft:overworld", DIM)),
]
# Races (jump.py): a gate that opens, stages, falls back to the last stage, a clock and records.
# The arena only knows who is in; it ends when the last player has left.
LAST, SHARE = 1200, 30  # ticks left to the others once this percentage of the players is at the top
CLOCK = f"{NS}:course"
clock = lambda path="txt", col="#ffd65c": {"storage": CLOCK, "nbt": path, "interpret": True, "color": col}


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
    F("pret", *zero, gate % "pink_stained_glass", f"schedule clear {NS}:{i}/sortie")
    F(
        "depart",
        *zero,
        gate % "pink_stained_glass",
        "tag @a remove mj_arrive",
        f"scoreboard players set @a[tag=mj_vivant_{i}] mj_etape 0",
        f"team join mj_course @a[tag=mj_vivant_{i}]",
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
        f"execute if score #{i}_t mj_n matches 60 run " + gate % "air",
        f"execute as {racers} at @s run function {NS}:{i}/joueur",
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
    if g in WELLS:  # in the water: the next well; on anything else, once below the edge: again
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
    for k, (a, b, c, yaw, _) in enumerate(checks):
        F(
            f"retour_{k}",
            f"tp @s {a + 0.5} {b} {c + 0.5} {yaw} 0",
            "execute at @s run playsound entity.player.splash master @s ~ ~ ~ 0.4 1.5",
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
            player.append(
                f"{at(k - 1)} @s[x={a - 3},y={b - 1},z={c - 3},dx=6,dy=3,dz=6] run return run function {NS}:{i}/etape_{k}"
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
    if g not in WELLS:
        x, y, z, r = g["finish"]
        player.append(  # standing anywhere on the summit
            f"execute if score @s mj_etape matches {last} positioned {x + 0.5} {y} {z + 0.5} if entity @s[distance=..{r}]"
            f" at @s unless entity @s[y=-64,dy={y + 63}] if {landed} run function {NS}:{i}/arrivee"
        )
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
        f"scoreboard players operation @s mj_place = #{i}_a mj_n",
        f"function {NS}:{i}/temps",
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
        *([f"function {NS}:{i}/regarde"] if g in WELLS else []),
    )
    if g in WELLS:
        F(
            "regarde",
            "gamemode spectator @s",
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
        f"tellraw @a[tag=mj_{i}] " + SNBT({"text": "  Nouveau record du serveur !", "color": "#ffd65c"}),
        "tag @s add mj_champion",
        f"data modify entity @e[type=text_display,tag=mj_record_{i},limit=1] text set value "
        + SNBT(
            [RECORD, {"selector": "@a[tag=mj_champion,limit=1]", "color": "white"}, {"text": "  "}, clock(i)]
        ),
        "tag @s remove mj_champion",
    )
    F(
        "termine",
        f"function {NS}:phase/{i}_3",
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


for g in RACES:
    tick += ["# Race", *race(g)]
charge += [
    *(f"scoreboard objectives add {k} dummy" for k in ("mj_etape", "mj_place", "mj_temps", "mj_record")),
    *(f"scoreboard objectives add {g['best']} dummy" for g in RACES if "best" in g),
    *(f"scoreboard players set #{n} mj_n {n}" for n in (5, 20, 100, 1200)),
    "team add mj_course",
    "team modify mj_course collisionRule never",  # nobody pushes anybody off
]
own_sec = {}
for g in LATE_JOIN:
    lines = (
        {
            "hide": hide_rules,
            "murder": murder_rules,
            "loup": loup_rules,
            "build": build_rules,
            "dac": dac_rules,
        }[g["game"]]
    )(
        g,
        SimpleNamespace(
            W=W,
            MAP=MAP,
            fn=fn,
            data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content)),
            NS=NS,
            SC=SC,
            SNBT=SNBT,
            FULL=FULL,
            bar=bar,
            leave=leave,
            number=GAMES.index(g) + 1,
            map=ARENAS[g["id"]],
        ),
    )
    tick += [f"# {g['name']}", *lines["tick"]]
    own_sec[g["id"]] = lines["second"]
    charge += lines["load"]
# The evening, led from MineControl: send everyone to a game, call everyone back, places of a game.
ANY = "".join(f",tag=!mj_{g['id']}" for g in GAMES)
shout = lambda who, small, big, col: [
    f"title {who} times 5 45 10",
    f"title {who} subtitle " + SNBT({"text": big, "color": col, "bold": True}),
    f"title {who} title " + SNBT({"text": SC(small), "color": "white"}),
    f"execute as {who} at @s run playsound block.note_block.chime master @s ~ ~ ~ 1 1.2",
]
for g in GAMES:
    i = g["id"]
    alive = f"@a[tag=mj_vivant_{i}]"
    W(
        fn / f"soiree/fin_{i}.mcfunction",  # out of the game: as many players were left, winner included
        "$scoreboard players set $(nom) mj_rang 0\n"
        f"execute store result score #reste mj_n if entity {alive}\n"
        f"scoreboard players operation #reste mj_n += #{i}_g mj_n\n"
        f"$execute if score #{i}_x mj_n matches 0 if entity @a[name=$(nom),tag=mj_vivant_{i}]"
        " run scoreboard players operation $(nom) mj_rang = #reste mj_n\n"
        f"$tag @a[name=$(nom)] remove mj_vivant_{i}\n",
    )
    if g in OWN:  # the place we gave; 101: none
        who = f"@a[name=$(nom),tag=mj_vivant_{i}"
        placed = (
            "mj_arrive"
            if g in RACES
            else {
                "dac": "mj_dc_classe",
                "hide": "mj_hs_classe",
                "murder": "mj_mu_classe",
                "loup": "mj_lg_classe",
            }.get(g["game"], "mj_bb_classe")
        )
        W(
            fn / f"soiree/fin_{i}.mcfunction",
            "$scoreboard players set $(nom) mj_rang 0\n"
            f"$execute if score #{i}_x mj_n matches 0 if entity {who}] run scoreboard players set $(nom) mj_rang 101\n"
            f"$execute if score #{i}_x mj_n matches 0 if entity {who},tag={placed}]"
            " run scoreboard players operation $(nom) mj_rang = $(nom) mj_place\n"
            + (f"$execute as {who}] at @s run function {NS}:{i}/oublie\n" if g in LATE_JOIN else "")
            + f"$tag @a[name=$(nom)] remove mj_vivant_{i}\n",
        )
    for how, value in (("gagne", 1), ("egal", 100)):  # 100: still in when the time was up
        W(
            fn / f"soiree/{how}_{i}.mcfunction",
            "$scoreboard players set $(nom) mj_rang 0\n"
            f"$execute if score #{i}_x mj_n matches 0 if entity @a[name=$(nom),tag=mj_vivant_{i}]"
            f" run scoreboard players set $(nom) mj_rang {value}\n"
            f"$tag @a[name=$(nom)] remove mj_vivant_{i}\n"
            + (f"scoreboard players set #{i}_g mj_n 1\n" if value == 1 else ""),
        )
    others = [o["id"] for o in GAMES if o is not g]
    free = "".join(f",tag=!mj_vivant_{o['id']}" for o in GAMES)
    W(
        fn / f"soiree/aller_{i}.mcfunction",
        "\n".join(
            shout(f"@a[tag=!mj_{i}{free}]", "prochain jeu", g["name"], g["hexa"])
            + [f"execute as @a[tag=mj_{o}{free}] at @s run {leave}" for o in others]
            + [f"schedule function {NS}:soiree/entrer_{i} 50t"]
        )
        + "\n",
    )
    W(
        fn / f"soiree/entrer_{i}.mcfunction",
        f'execute as @a[{ANY[1:]}] at @s run function {NS}:menu {{menu:"mj_entrer_{i}"}}\n',
    )
W(
    fn / "soiree/rappel.mcfunction",  # nobody scores in a game cut short
    "\n".join(
        [f"scoreboard players set #{g['id']}_x mj_n 1" for g in GAMES]
        + [f"schedule clear {NS}:soiree/entrer_{g['id']}" for g in GAMES]
        + [f"schedule clear {NS}:{g['id']}/sortie" for g in OWN]
        + shout("@a", "retour au hub", NAME, "#ff9ecf")
        + [f"execute as @a[tag=mj_{g['id']}] at @s run {leave}" for g in GAMES]
    )
    + "\n",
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


W(fn / "sol.mcfunction", "gamemode survival @s\ngamemode adventure @s\n")
sec = [
    "scoreboard players set #t mj_n 0",
    f"execute in {DIM} as @a[distance=0..,gamemode=adventure,nbt={{abilities:{{mayfly:1b}}}}] run function {NS}:sol",
    f"execute in {DIM} as @a[distance=0..,{WATCH}] unless score @s mj_tenu matches 1.."
    f" unless score @s mj_retour matches 1.. run function {NS}:spectre/aide",
    *[
        f"execute in minecraft:overworld run bossbar set {NS}:hub_{k} players @a[distance=0..]"
        for k in (1, 2)
    ],
    "execute store result score #tous mj_n if entity @a",
    *put("#tous", "tous"),
]
charge += newbar(f"{NS}:hub_1") + newbar(f"{NS}:hub_2")
sec.append(f"data modify storage {ST} t.jeux set value []")
for g in GAMES:
    i = g["id"]
    b = f"{NS}:{i}"
    ic, col = NEED[i]
    sc = lambda n: {"score": {"name": n, "objective": "mj_n"}, "color": "white", "bold": True}
    charge += newbar(
        b + "_1", row(pill(ic, seg(g["name"], col)), pill("carte", seg(g["map"], "#8fe08f")))
    ) + newbar(b + "_2")
    # In the lobby, line 2 only names the games somebody plays: it stays short whatever their number
    W(
        fn / f"hud/{i}_hub.mcfunction",
        f"$data modify storage {ST} t.jeux append value "
        + SNBT(
            {
                "text": "",
                "extra": [*pill(ic, seg(g["name"] + " ", col), raw(f"$({i})", "white")), {"text": hud.GAP}],
            }
        )
        + "\n",
    )
    # phases told by the arena itself: 0 waiting, 1 countdown, 2 game, 3 end
    for k, t in ((0, 0), (1, 21), (2, 60 * g.get("minutes", 5)), (3, 9 if g in OWN else 6)):
        W(
            fn / f"phase/{i}_{k}.mcfunction",
            # everybody left in the middle of the day: the other arenas get their evening back
            (
                f"execute unless score #{i}_p mj_n matches 0 run function {NS}:{i}/pret\n"
                if g in LOUP and k == 0
                else ""
            )
            + f"scoreboard players set #{i}_p mj_n {k}\nscoreboard players set #{i}_s mj_n {t}\n"
            + (f"scoreboard players set #{i}_d mj_n 0\n" if k < 2 else "")
            + (
                f"scoreboard players set #{i}_g mj_n 0\nscoreboard players set #{i}_x mj_n 0\ntag @a remove mj_vivant_{i}\n"
                if k == 1
                else ""
            )
            + (f"function {NS}:{i}/{'depart' if k == 2 else 'pret'}\n" if g in OWN and k in (1, 2) else "")
            + (
                f"execute as @a[tag=mj_vivant_{i},tag=!mj_arrive,scores={{mj_etape=0..}}] at @s run function {NS}:{i}/perdu\n"
                if g in RACES and k == 3
                else ""
            ),
        )
    sec.append(f"tag @a[tag=mj_vivant_{i},tag=!mj_{i}] remove mj_vivant_{i}")
    sec += [
        f"execute store result score #{i} mj_n if entity @a[tag=mj_{i}]",
        f"execute store result score #{i}_vie mj_n if entity @a[tag=mj_{i},"
        + (
            "tag=mj_hs_cache]"
            if g in HIDE
            else "tag=mj_mu_vivant]"
            if g in MURDER
            else "tag=mj_lg_vivant]"
            if g in LOUP
            else "tag=mj_bb_joue]"
            if g in BUILD
            else "tag=mj_dc_joue]"
            if g in DAC
            else f"tag=mj_vivant_{i}]"
            if g in RACES
            else "gamemode=survival]"
        ),
        f"execute if score #{i}_s mj_n matches 1.. run scoreboard players remove #{i}_s mj_n 1",
        f"execute unless score #{i} mj_n matches 1.. run function {NS}:phase/{i}_0",
        f"execute unless score #{i}_p mj_n matches 0..3 run function {NS}:phase/{i}_0",
        f"execute if score #{i}_p mj_n matches 3 if score #{i}_s mj_n matches 0 run function {NS}:phase/{i}_0",
        f"execute if score #{i}_p mj_n matches 2 run scoreboard players operation #{i}_d mj_n > #{i}_vie mj_n",
        f"scoreboard players operation #m mj_n = #{i}_s mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        f"scoreboard players operation #s mj_n = #{i}_s mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        *(race_clock(i) if g in RACES else own_sec.get(i, ())),
        *put(f"#{i}", i),
        f"execute if score #{i} mj_n matches 1.. run function {NS}:hud/{i}_hub with storage {ST} t",
        *put(f"#{i}_vie", "v"),
        *put(f"#{i}_d", "d"),
        *put("#m", "m"),
        *put("#s", "s", "z"),
        *put("#s", "s1"),
        *([*put(f"#{i}_voix", "a"), *put(f"#{i}_votants", "b")] if g in BUILD else []),
        *[f"bossbar set {b}_{k} players @a[tag=mj_{i}]" for k in (1, 2)],
        *[
            f"execute if score #{i}_p mj_n matches {k} run function {NS}:hud/{i}_{k} with storage {ST} t"
            for k in range(4)
        ],
        f"data modify entity @e[type=text_display,tag=mj_titre_{i},limit=1] text set value "
        + SNBT(
            [
                {"text": SC(g["name"]) + "\n", "color": g["color"], "bold": True},
                {"text": "● ", "color": "green", "bold": False},
                sc(f"#{i}"),
                {"text": " " + SC("joueurs"), "color": "gray", "bold": False},
            ]
        ),
    ]
    many = pill("gens", raw(f"$({i})", "white"), seg(f"/{SLOTS} joueurs", GR))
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
                ("$" if "$(" in (t := SNBT(r)) else "") + f"{when}bossbar set {b}_2 name {t}\n"
                for when, r in rows
            ),
        )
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
sec.append(f"function {NS}:hud/hub with storage {ST} t")
mist = [RP[i] for i in range(12, len(RP) - 10, 22)] + [(POOL[0] + 4, POOL[1] + 4), (POOL[0] - 4, POOL[1])]
for x, z in mist:
    sec.append(
        f"execute in minecraft:overworld positioned {x:.1f} {G + 1.3} {z:.1f} if entity @a[distance=..40] run particle white_ash ~ ~ ~ 3 0.4 3 0 10 normal"
    )
sec += [
    "scoreboard players add #son mj_n 1",
    f"execute if score #son mj_n matches 9.. run function {NS}:sons",
]
snd = lambda x, y, z, n, v, p, d=24: (
    f"execute in minecraft:overworld positioned {x} {y} {z} run playsound {n} ambient @a[distance=..{d}] ~ ~ ~ {v} {p}"
)
W(
    fn / "sons.mcfunction",
    "\n".join(
        [
            "scoreboard players set #son mj_n 0",
            snd(POOL[0], G + 8, POOL[1], "block.amethyst_block.chime", 0.5, 0.7),
            snd(9, G + 1, 29, "block.water.ambient", 0.25, 1),
            snd(-80, G + 8, 2, "block.water.ambient", 0.4, 1),
            snd(-46, G + 6, 12, "block.cherry_leaves.step", 0.5, 0.8),
            snd(-66, G + 9, 46, "block.bell.use", 0.08, 0.7, 30),
        ]
    )
    + "\n",
)
W(fn / "charge.mcfunction", "\n".join(charge) + "\n")
W(fn / "seconde.mcfunction", "\n".join(sec) + "\n")
W(pack / "data/minecraft/tags/function/load.json", J({"values": [f"{NS}:charge"]}))
W(fn / "tick.mcfunction", "\n".join(tick) + "\n")
W(pack / "minecontrol.json", J({"revision": REVISION}))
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
c["tablist"].update(
    header=["", TITLE, "<dark_gray>" + "─" * 24],
    footer=[
        "<dark_gray>" + "─" * 24,
        "<gray>"
        + SC("en ligne")
        + " <white><online>  <dark_gray>•  <gray>"
        + SC("ping")
        + " <white><ping> ms",
        "",
    ],
)
c["world_settings"]["disable_mob_spawning"] = False  # the game rule already stops mobs; characters need it
c["double_jump"].update(cooldown=1, launch_power=1.1)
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
        "actions": ["[MENU] jeux", "[SOUND] UI_BUTTON_CLICK"],
    }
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


def slots(n):
    """Centred columns on the middle row of a 45 slot chest."""
    return {
        1: [4],
        2: [3, 5],
        3: [2, 4, 6],
        4: [1, 3, 5, 7],
        5: [0, 2, 4, 6, 8],
        6: [1, 2, 3, 5, 6, 7],
        7: list(range(1, 8)),
    }.get(n, list(range(min(n, 9))))


items = {}
for col, g in zip(slots(len(GAMES)), GAMES):
    a = g["arena"].lower()
    items[g["id"]] = {
        "material": g["icon"].upper(),
        "amount": 1,
        "slot": 18 + col,
        "glow": True,
        "display_name": f"<{g['hexa']}><b>{g['name']}</b>",
        "item_flags": ["HIDE_ATTRIBUTES"],
        "lore": [""]
        + ["<gray>" + r for r in g["rules"]]
        + ["", f"<white>{SHOWN(g)} à {SLOTS} joueurs", "", "<green>Clique pour jouer"],
        "actions": ["[CLOSE]", f"[COMMAND] {a} join"],
    }
    items[g["id"] + "_voir"] = {
        "material": "ENDER_EYE",
        "amount": 1,
        "slot": 27 + col,
        "display_name": "<yellow>Regarder",
        "lore": [f"<gray>Voir la partie de {g['name']} en cours"],
        "actions": ["[CLOSE]", f"[COMMAND] {a} spectate"],
    }
used = {i["slot"] for i in items.values()}
edge = [s for s in range(45) if s // 9 in (0, 4) or s % 9 in (0, 8)]
items["bord"] = {
    "material": "PURPLE_STAINED_GLASS_PANE",
    "display_name": " ",
    "slots": [str(s) for s in edge if s not in used],
}
items["fond"] = {"material": "BLACK_STAINED_GLASS_PANE", "display_name": " ", "slot": -1}
W(
    ak / "menus/jeux.yml",
    D(
        {
            "slots": 45,
            "title": "<dark_purple><b>✿ " + SC("choisis ton jeu") + " ✿",
            "refresh": {"enabled": False, "rate": 40},
            "items": items,
        }
    ),
)
W(
    ak / "data.yml",
    D({"chat_locked": False})
    + "spawn:\n  ==: org.bukkit.Location\n  world: world\n  x: 0.5\n  y: 101.0\n  z: 9.5\n  pitch: 0.0\n  yaw: 180.0\n",
)
c = A("commands.yml")
c["custom_commands"] = {"jeux": {"aliases": ["menu"], "actions": ["[MENU] jeux"]}}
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
    }
)
W(z / "config.yml", D(c))
# The titles of the windows are read on light grey
ink = lambda c: "#" + "".join(f"{int(c[k : k + 2], 16) * 45 // 100:02x}" for k in (1, 3, 5))
for g in GAMES:
    a = g["arena"].lower()
    X = g["hexa"]
    pane = g["glass"].upper() + "_PANE"
    btn = lambda slots, mat, name, lore, cmds, **k: {
        "slots": slots,
        "item": {"material": mat, "name": name, "lore": lore, **k},
        "sound": "UI_BUTTON_CLICK",
        "actions": [{"type": "close"}] + ([{"type": "player_command", "commands": cmds}] if cmds else []),
    }
    it = {
        "bord": {
            "slots": ["0-3", "5-9", "17-18", "26-27", "35-39", "41-44"],
            "item": {"material": pane, "name": " "},
        },
        "fond": {
            "slots": ["10-16", "19", "21", "23", "25", "28-34"],
            "item": {"material": "BLACK_STAINED_GLASS_PANE", "name": " "},
        },
        "infos": {
            "slot": 4,
            "item": {
                "material": g["icon"].upper(),
                "name": f"<{X}><b>{SC(g['name'])}</b>",
                "glow": True,
                "flags": ["HIDE_ATTRIBUTES"],
                "lore": [""]
                + ["<gray>" + l for l in g["rules"]]
                + [
                    "",
                    f"<#ff9ecf>◆ <gray>{SC('joueurs')} <white>{SHOWN(g)} à {SLOTS}",
                    f"<#ff9ecf>◆ <gray>{SC('carte')} <white>{g['map']}",
                ],
            },
        },
        "jouer": btn(
            [20],
            "LIME_CONCRETE",
            "<green><b>▶ " + SC("jouer") + "</b>",
            [
                "",
                "<gray>Départ 20 secondes après",
                "<gray>le premier joueur" if LEAST(g) == 1 else "<gray>le deuxième joueur",
                "",
                "<green>Clique pour rejoindre",
            ],
            [f"{a} join"],
            glow=True,
        ),
        "voir": btn(
            [22],
            "ENDER_EYE",
            "<yellow><b>" + SC("regarder") + "</b>",
            [
                "",
                f"<gray>Suis la partie {'en volant' if g in FLYING else 'depuis le balcon'}",
                "",
                "<yellow>Clique pour regarder",
            ],
            [f"{a} spectate"],
        ),
        "autres": btn(
            [24],
            "COMPASS",
            "<#c77dff><b>" + SC("tous les jeux") + "</b>",
            ["", "<gray>Ouvre la liste des mini-jeux"],
            ["jeux"],
        ),
        "fermer": btn([40], "BARRIER", "<red>" + SC("fermer"), [], []),
    }
    W(
        z / f"inventories/mj_{g['id']}.yml",
        D({"size": 45, "name": f"<{ink(X)}><b>{SC(g['name'])}</b>", "items": it}),
    )
# Hide and Seek: the objects one can turn into, and the sounds one can make
for g in HIDE:
    for file, title, lore, order, found, extra in (
        (
            "deguise",
            "choisis ton objet",
            "Clique pour te déguiser",
            "mj_choix",
            [(block.split("[")[0], name.split(" ", 1)[1].capitalize()) for block, name in PROPS],
            {"sound": "UI_BUTTON_CLICK"},
        ),
        # no click on top of the sound itself
        ("bruit", "fais du bruit", "Clique pour te faire entendre", "mj_son", [s[:2] for s in SOUNDS], {}),
    ):
        size = 18 + -(-len(found) // 9) * 9  # whole rows of nine between two borders
        it = {
            "bord": {
                "slots": ["0-8", f"{size - 9}-{size - 1}"],
                "item": {"material": g["glass"].upper() + "_PANE", "name": " "},
            }
        }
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
        W(
            z / f"inventories/mj_{file}.yml",
            D({"size": size, "name": f"<{ink(g['hexa'])}><b>{SC(title)}</b>", "items": it}),
        )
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
    around = lambda: {
        "bord": {
            "slots": ["0-9", "17-18", "26-27", "35-44"],
            "item": {"material": g["glass"].upper() + "_PANE", "name": " "},
        }
    }
    window = lambda name, title, it: W(
        z / f"inventories/mj_lg_{name}.yml",
        D({"size": 45, "name": f"<{ink(g['hexa'])}><b>{SC(title)}</b>", "items": it}),
    )
    for name, title, lore, blank in LOUP_MENUS:
        it = around()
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
        window(name, title, it)
    it = around()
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
    window("sorciere", "tes potions", it)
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
    (f"entrer_{g['id']}", f"{g['arena'].lower()} join") for g in GAMES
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
h = hud.build(raw_pack)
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
            "description": " ".join(g["rules"]),
            "min_players": SHOWN(g),
            "max_players": SLOTS,
        }
        for g in GAMES
    ],
    "folders": ["plugins/BattleArena/arenas"],  # present and empty: no sample games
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
            {"text": "Affichage des mini-jeux : petit pack de textures, quelques Ko."}
        ),
    },
}
BUNDLE.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(BUNDLE, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
    entry = lambda n, data: out.writestr(
        zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED, 9
    )
    entry("manifest.json", J(manifest))
    [
        entry("files/" + f.relative_to(S).as_posix(), f.read_bytes())
        for f in sorted(S.rglob("*"))
        if f.is_file()
    ]
shutil.rmtree(S)
print("bundle", BUNDLE.stat().st_size, "octets, pack", name)
