"""The evening, led from MineControl: send everyone to a game, call everyone back, places of a game."""

from jeux.hide_seek.regles import mark as hide_mark
from jeux.liste import ALL, GAMES
from lobby import profil
from moteur import rejouer, veille
from moteur.arenes import DUELS, HALLS, LATE_JOIN, MAPPED, OWN, RACES
from moteur.commun import LOBBY, NAME, NS, SNBT, W, leave, shout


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


def soiree(site):
    """The functions that MineControl calls, for each arena."""
    fn = site.fn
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
