"""What stands in the lobby and in the arenas: icons, signs, characters, secrets."""

from types import SimpleNamespace

from jeux.liste import ALL, GAMES
from lobby import classement, personnages, quartiers
from lobby.hub import BELL, FALLS, GROVE, RING
from moteur.arenes import AREA, DUELS, HANAKO, MURDER, RACES
from moteur.commun import DIM, KANJI, NAME, NS, SC, SNBT, J, T, W
from moteur.regles import DUEL
from outils.dessin.bruit import G
from outils.dessin.jardin import PAG, TEA
from outils.dessin.pagoda import F0, PITCH
from outils.regles import efface, monstres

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
SPIN = lambda x, y, z, icon, size: (
    f"summon item_display {x} {y} {z} "
    + '{Tags:[mj_deco,mj_spin],teleport_duration:2,brightness:{sky:15,block:15},item:{id:"minecraft:'
    + f'{icon}",count:1}},'
    + T % (size, size, size)
    + "}"
)
# The record of each race, in front of its gate; kept by updates, unlike the other signs
RECORD = {"text": SC("record du parcours") + "\n", "color": "#ff9ecf", "bold": True}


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


px, pz = PAG
# secrets: a place to step in, counted once per player
SECRETS = {
    "sanctuaire": (px + 2, F0 + 4 * PITCH + 1, pz, "Le petit sanctuaire"),
    "cascade": (FALLS[0] + 5, G + 8, FALLS[1], "La source cachée"),
    "bambous": (GROVE[0], G + 1, GROVE[1], "La clairière aux bambous"),
    "cloche": (BELL[0], G + 5, BELL[1], "La cloche du soir"),
}


def panneaux(site):
    """« deco » puts them in the lobby again, « deco/<arena> » in an arena that wakes up."""
    deco, fn, pack = site.deco, site.fn, site.pack
    deco += [
        "scoreboard players add #deco mj_n 1",  # each arena renews its own signs when it wakes up
        "execute in minecraft:overworld as @e[tag=mj_deco,distance=0..] at @s run function minijeux:efface",
        "execute in minecraft:overworld run kill @e[type=armor_stand,distance=0..]",
        "execute in minecraft:overworld run kill @e[type=item,distance=0..]",
        "clear @a lantern",
    ]
    for (x, z), g in zip(site.spots, GAMES):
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
    for g in MURDER:  # the bookcases one walks through: a picture where the wall has a hole
        site.signs[g["id"]] += [
            f"execute in {DIM} run summon block_display {x} {y} {z} "
            + '{Tags:[mj_deco],block_state:{Name:"minecraft:bookshelf"}}'
            for x, y, z in g["false"]
        ]
    for g in RACES:
        x1, y, z1, _, _, z2 = g["shutter"]
        tag = "mj_record_" + g["id"]
        text = TXT(
            *g.get("sign", (x1 - 1.5, y + 3.2, (z1 + z2 + 1) / 2)),
            1,
            [RECORD, {"text": SC("à prendre"), "color": "white"}],
            tag,
        )
        site.signs[g["id"]] += [
            f"execute if score #{g['id']}_oubli mj_n matches 1 in {DIM} run kill @e[type=text_display,tag={tag}]",
            f"scoreboard players set #{g['id']}_oubli mj_n 0",
            f"execute in {DIM} unless entity @e[type=text_display,tag={tag}] run {text}",
        ]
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
        deco.append(
            npc(RING[0] + side + 0.5, G + 1, RING[1] + 0.5, yaw, name, clan, name.lower(), hat, "katana")
        )
    for z, k in ((-1, "iron"), (2, "golden")):
        deco.append(
            f"summon armor_stand {px + 6.5} {F0 + 3 * PITCH + 1} {pz + z + 0.5 - 0.5} "
            + "{Tags:[mj_deco],Rotation:[90f,0f],Marker:1b,Invulnerable:1b,NoGravity:1b,DisabledSlots:4144959,equipment:{%s}}"
            % ",".join(
                f'{p}:{{id:"minecraft:{k}_{n}",count:1}}'
                for p, n in (
                    ("head", "helmet"),
                    ("chest", "chestplate"),
                    ("legs", "leggings"),
                    ("feet", "boots"),
                )
            )
        )
    deco += classement.signs(TXT, SC) + quartiers.signs(TXT, SC)
    for name, lines in classement.functions(NS).items():
        W(fn / f"classement/{name}.mcfunction", "\n".join(lines) + "\n")
    for name, lines in (efface.files(NS) | monstres.functions(NS) | quartiers.functions(NS)).items():
        W(fn / f"{name}.mcfunction", "\n".join(lines) + "\n")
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
            site.signs[g["id"]] += [
                f"execute in {DIM} run {line}" for line in DUEL[g["game"]].decor(g, tools)
            ]
    for g in HANAKO:  # the plates of the rooms: no light of their own, the lamp has to find them
        site.signs[g["id"]] += [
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
        lines = [f'function {NS}:deco/retire {{ou:"{where}"}}', *site.signs[g["id"]]]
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
