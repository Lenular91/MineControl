"""The ways out of a game: the bed of the players, the two keys of the spectators."""

from moteur import veille
from moteur.arenes import AREA, BALCONY, VAST
from moteur.commun import NS, OUT, SC, SNBT, J, W, bar, leave

# Who is out watches in spectator mode, where no item works: two keys held for a second are the way out.
# Up and down at once: the player stays where they are meanwhile.
KEYS = ("sneak", "jump")
WATCH = (
    "gamemode=spectator,scores={mj_lieu=1..}"  # a murder and the wolves have spectators from the balcony too
)
WATCHING = WATCH + ",tag=!mj_pv_attend"  # not those who come back in a few seconds


def lit(site):
    """The bed in the last slot: no window, a click starts a countdown and another one cancels it."""
    fn, pack = site.fn, site.pack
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
                        "conditions": {
                            "item": {"predicates": {"minecraft:custom_data": {"mj": "fondateur"}}}
                        },
                    }
                },
                "rewards": {"function": f"{NS}:fondateur/clic"},
            }
        ),
    )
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


def flown(g):
    """Where the spectators of an arena may fly, and where they come back to."""
    w = AREA(g)
    return {"b": BALCONY(g), "x": g["x"] - w, "y": 30, "z": -w, "l": 2 * w, "h": 320 if g in VAST else 250}


def spectateurs(site):
    """They fly in spectator mode, where no item works: two keys held for a second are the way out."""
    fn, pack = site.fn, site.pack
    W(
        pack / f"data/{NS}/predicate/partir.json",
        J(
            {
                "condition": "minecraft:entity_properties",
                "entity": "this",
                "predicate": {
                    "type_specific": {"type": "minecraft:player", "input": dict.fromkeys(KEYS, True)}
                },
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
                "title @s subtitle "
                + SNBT({"text": "vole où tu veux pour suivre la partie", "color": "white"}),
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
