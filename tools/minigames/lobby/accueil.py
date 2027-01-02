"""The gates of the games, the titles over them, and the life of the lobby."""

from jeux.liste import ALL, GAMES
from lobby import guides
from lobby.hub import BELL, FALLS, GROVE, LANDING, POOL, RP
from moteur import structures, veille
from moteur.arenes import DUELS, MAPPED, NUMBER
from moteur.commun import GR, NAME, NS, SC, SNBT, ST, J, W
from outils.dessin.bruit import G
from rendu.barres import put
from rendu.hud import pill, raw, row, seg


def portes(site):
    """A click on a character or an icon opens the window of its game."""
    fn, pack = site.fn, site.pack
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
            else f'at @s run function {NS}:menu/porte {{i:"{g["id"]}",n:{NUMBER[g["id"]]}}}'
        )
        for who, lines in clicks.values():
            lines.append(f"execute if entity @s[tag=mj_{g['id']}] on {who} {go}")
            # who stands there is about to play, who leafs through the compass is not: only the gate wakes the map
            if g in DUELS:
                lines.append(f"execute if entity @s[tag=mj_{g['id']}] on {who} run function {NS}:salon/{g['id']}/prepare")
            elif g not in MAPPED:
                lines.append(f"execute if entity @s[tag=mj_{g['id']}] on {who} run {veille.wake(NS, g['id'])}")
    for tag, run in guides.clicks(NS):
        for who, lines in clicks.values():
            lines.append(f"execute if entity @s[tag={tag}] on {who} at @s run {run}")
    for way, (_, lines) in clicks.items():  # as the character
        W(fn / f"accueil/clic_{way}.mcfunction", "\n".join([*lines, f"data remove entity @s {way}"]) + "\n")
    W(fn / "menu.mcfunction", "$zmenu open $(menu) @s false\n")


snd = lambda x, y, z, n, v, p, d=24: (
    f"execute in minecraft:overworld positioned {x} {y} {z} run playsound {n} ambient @a[distance=..{d}] ~ ~ ~ {v} {p}"
)
# A click picks the berries of a vine, and its light goes with them: they grow again
berries = lambda B: {k: b for k, b in B.items() if "berries=true" in b}


def accueil(site):
    """What the lobby does each second."""
    charge, deco, fn, sec = site.charge, site.deco, site.fn, site.sec
    lobby_sec = [
        "execute store result score #tous mj_n if entity @a",
        *put("#tous", "tous"),
        # every title over the gates: when they are put again, and when an arena has fallen asleep. Those of the
        # games under way, and the bar that names them, follow the arenas that are awake (guides.py)
        f"execute if score #portes mj_n matches 1.. run function {NS}:accueil/portes",
    ]
    doors = ["scoreboard players set #portes mj_n 0"]
    for g in GAMES:
        i = g["id"]
        title = f"@e[type=text_display,tag=mj_titre_{i},limit=1]"
        gate = (
            f"execute unless score #{i}_tout mj_n = #{i}_tout_vu mj_n run function {NS}:accueil/porte_{i}"
        )
        W(
            fn / f"accueil/jeu_{i}.mcfunction",
            "\n".join(
                [
                    f"scoreboard players operation #{i}_hub mj_n = #gd_tour mj_n",
                    *([gate] if i in site.spots else put(f"#{i}_tout", f"{i}_tout")),  # no gate, no title
                    f"execute if score #{i}_tout mj_n matches 1.. run function {NS}:hud/{i}_hub with storage {ST} t",
                ]
            )
            + "\n",
        )
        if i not in site.spots:
            continue
        doors.append(gate)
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
    deco.append("scoreboard players set #portes mj_n 1")
    charge.append(deco[-1])
    W(fn / "accueil/portes.mcfunction", "\n".join(doors) + "\n")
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
    lines = guides.write(site.lobby, SC)
    charge += lines["load"]
    lobby_sec += lines["second"] + [f"function {NS}:hud/hub with storage {ST} t"]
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
    assert not any(
        "berries=true" in b for g in ALL if g not in DUELS for b in site.maps[g["id"]].count
    )  # a duel draws its own again
    corner, vines = structures.structure(
        berries(site.hub)
    )  # 3,500 of them: as commands they would stay in memory
    site.structure("vignes").write_bytes(vines)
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
