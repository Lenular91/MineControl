"""The profile of a player: games, wins, records, achievements, and what they unlock (ADR 0079).

Everything is counted in the game and kept by its world, so a profile is right even when MineControl was closed.
MineControl only gives the rounds it kept before this existed (« importe »).

A game is counted when its player leaves it (soiree/fin_x), while they still wear its tags. During it, two marks:
``mj_pr_t`` the seconds they played, ``mj_pr_faute`` what they missed: a fall, a shot, being caught.
Scores: ``mj_pa_x`` and ``mj_vi_x`` the games and wins of each game, ``mj_me_x`` its record, ``mj_pa``, ``mj_vi``
and ``mj_su`` the totals, ``mj_suite`` the wins in a row. ``mj_honneur``, ``mj_trainee`` and ``mj_effet`` are what
they wear: the numbers below. They are kept by the worlds, so a number never changes its meaning: add at the end.

An achievement is one of the game (a toast, the page behind L). It gives a title, shown under the name and never
in it: MineControl reads names in the console. Rewards are only seen: they never change a game. Three of them are
for the founder alone (parures.py), who has a window of rewards of their own.
"""

import math
import re

from lobby import parures
from rendu import fenetres

OPEN, SUCCESS, REWARDS = (
    1,
    2,
    3,
)  # the orders of the trigger mj_prof, then 100 + a title, 200 + a trail, 300 + an effect
TITLE, TRAIL, EFFECT = 100, 200, 300
PINK, GOLD, GREY = "#ff9ecf", "#ffd166", "gray"
FIRST = "En balade"  # the title of who has none yet
PVP = (
    "bedwars",
    "rush",
    "tours",
    "hikabrain",
    "towers",
)  # those of an achievement: later games do not change it
FIGHTS = (*PVP, "gun_game")  # where the eliminations are counted
TOGETHER = ("hanako", "kamikakushi")
FEAST = 80  # ticks of a victory effect
MANY, MORE = 30, 100  # games
LUCKY, LEGEND = 10, 50  # wins

# name, title, what to do, item. Rows of seven in their window.
ACHIEVEMENTS = (
    ("premiere", "Premiers pas", "Nouvelle lanterne", "Finir une première partie", "lantern"),
    ("habitue", "Comme à la maison", "Âme du jardin", f"Jouer {MANY} parties", "cherry_sapling"),
    ("pilier", "Toutes les lanternes", "Esprit des lanternes", f"Jouer {MORE} parties", "soul_lantern"),
    ("chance", "La chance sourit", "Porte-bonheur", f"Gagner {LUCKY} parties", "gold_ingot"),
    ("legende", "On parle de toi", "Légende de Hanami", f"Gagner {LEGEND} parties", "nether_star"),
    ("serie", "Rien ne t'arrête", "Tempête", "Gagner 3 parties de suite", "blaze_powder"),
    ("curieux", "Le grand tour", "Globe-trotter", "Jouer à tous les jeux", "compass"),
    ("volcan", "Sur des braises", "Pied léger", "Tenir 2 minutes à TNT Run", "tnt"),
    ("glace", "Brise la glace", "Brise-glace", "Gagner 5 parties de Spleef", "diamond_shovel"),
    ("goutte", "Pile dedans", "Goutte d'eau", "Réussir un dé à coudre", "heart_of_the_sea"),
    ("sommet", "Sans un faux pas", "Pas de chat", "Finir un Jump sans tomber", "feather"),
    ("plume", "Léger comme une plume", "Plume", "Finir un Dropper sans rater un puits", "water_bucket"),
    ("cache", "Rien vu, rien entendu", "Introuvable", "Hide and Seek : ne jamais être trouvé", "spyglass"),
    ("batisseur", "Œuvre d'art", "Mains d'or", "Gagner un Build Battle", "brush"),
    ("lame", "Dans l'ombre", "Ombre de l'auberge", "Gagner un Murder en étant le tueur", "iron_sword"),
    (
        "fleche",
        "Une seule flèche",
        "Œil de faucon",
        "Murder : démasquer le tueur, sans rater une flèche",
        "bow",
    ),
    ("loup", "Pleine lune", "Grand méchant loup", "Gagner un Loup-garou avec les loups", "wolf_armor"),
    ("village", "La voix du hameau", "Voix du hameau", "Gagner un Loup-garou avec le village", "bell"),
    ("lit", "Bien bordé", "Sommeil léger", "Gagner un BedWars, ton lit encore debout", "red_bed"),
    ("muraille", "On ne passe pas", "Muraille", "Gagner un Hikabrain sans prendre un point", "sandstone"),
    ("dix", "Dix d'un coup", "Tornade", "Faire 10 éliminations dans une partie", "diamond_sword"),
    (
        "armes",
        "Cinq victoires, cinq jeux",
        "Art de la guerre",
        "Gagner dans chacun des 5 jeux PvP",
        "netherite_sword",
    ),
    ("ecole", "La cloche a sonné", "Fin des cours", "S'échapper de l'école de Hanako", "poppy"),
    (
        "silence",
        "Pas un bruit",
        "Élève modèle",
        "Hanako : s'échapper sans se faire attraper",
        "ominous_bottle",
    ),
    ("foret", "Au bout du chemin", "Passager de nuit", "Finir Kamikakushi", "creaking_heart"),
    (
        "insaisissable",
        "Personne derrière toi",
        "Insaisissable",
        "Finir Kamikakushi sans se faire attraper",
        "ender_eye",
    ),
    ("capitaine", "À bon port", "Capitaine", "Gagner une course de bateaux", "cherry_boat"),
    (
        "pilote",
        "Trajectoire parfaite",
        "Pilote de glace",
        "Finir une course de bateaux sans tomber à l'eau",
        "blue_ice",
    ),
)
NUMBER = {a[0]: k for k, a in enumerate(ACHIEVEMENTS, 1)}
# name, words, item, the achievement that unlocks it
TRAILS = (
    ("petales", "Pétales de cerisier", "pink_petals", "premiere"),
    ("lucioles", "Lucioles", "firefly_bush", "habitue"),
    ("erable", "Feuilles d'érable", "red_dye", "curieux"),
    ("musique", "Notes de musique", "note_block", "serie"),
    ("etincelles", "Étincelles", "end_rod", "chance"),
    ("follets", "Feux follets", "soul_torch", "ecole"),
    ("flocons", "Flocons", "snowball", "capitaine"),
)
EFFECTS = (
    ("pluie", "Pluie de pétales", "cherry_leaves", "habitue"),
    ("feu", "Feu d'artifice", "firework_rocket", "chance"),
    ("vague", "Grande vague", "prismarine_crystals", "goutte"),
    ("dragon", "Dragon d'or", "dragon_breath", "armes"),
    ("eclipse", "Éclipse", "black_candle", "lame"),
    ("lanternes", "Envol de lanternes", "lantern", "pilier"),
)
SQUARES = [(r, c) for r in (1, 2, 3, 4) for c in range(1, 8)]  # of the achievements
GAMES_AT = [(r, c) for r in (1, 2, 3) for c in range(9)]
TRAILS_AT = [(2, c) for c in range(1, 8)]
EFFECTS_AT = [(4, c) for c in range(1, 7)]
assert len(ACHIEVEMENTS) == len(SQUARES)

soft = lambda text: text.replace(" ", "\u00a0")  # a plain space would end the argument of a window
has = lambda NS, name: f"advancements={{{NS}:succes/{name}=true}}"


def counted(NS, i):
    """The line of soiree/x_i that counts the game of who leaves it."""
    return f"$execute as @a[name=$(nom),tag=mj_vivant_{i}] at @s run function {NS}:profil/compte_{i}\n"


def feast(NS, a):
    """At the end of a game with places of our own: its winners, with the effect they chose."""
    if a.placed is None or a.base in TOGETHER:  # it would spoil the end of a horror game
        return ""
    return (
        f"execute if score #{a.id}_x mj_n matches 0 if score #{a.id}_prof mj_n matches 2.."
        f" as @a[tag=mj_vivant_{a.id},tag={a.placed},scores={{mj_place=1,mj_effet=1..}}] at @s"
        f" run function {NS}:profil/fete\n"
    )


def records(games):
    """game -> its records: (words, objective, how it is written)."""
    out = {}
    for g in games:
        own = f"mj_me_{g.id}"
        if g.races:
            out[g.id] = [
                ("Meilleur temps" + (f", {name}" if len(g.races) > 1 else ""), best, "ticks")
                for name, best in g.races
            ]
        elif g.id in ("tnt_run", "spleef"):
            out[g.id] = [("Survie la plus longue", own, "secondes")]
        elif g.id == "hide_seek":
            out[g.id] = [("Cachette la plus longue", own, "secondes")]
        elif g.id in TOGETHER:
            out[g.id] = [("Sortie la plus rapide", own, "secondes")]
        elif g.id == "de_a_coudre":
            out[g.id] = [("Sauts réussis en une partie", own, "nombre")]
        elif g.id == "block_party":
            out[g.id] = [("Manches réussies en une partie", own, "nombre")]
        elif g.id == "murder":
            out[g.id] = [("Tueurs démasqués", own, "nombre")]
        elif g.id == "pictionary":
            out[g.id] = [("Points en une partie", own, "nombre")]
        elif g.id == "telephone":
            out[g.id] = [("Coups de cœur en une partie", own, "nombre")]
        elif g.id == "imposteur":
            out[g.id] = [("Tâches en une partie", own, "nombre")]
        elif g.id == "peinture":
            out[g.id] = [("Cases peintes en une partie", own, "nombre")]
        elif g.id == "banniere":
            out[g.id] = [("Bannières rapportées en une partie", own, "nombre")]
        elif g.id in FIGHTS:
            out[g.id] = [("Éliminations en une partie", own, "nombre")]
        else:
            out[g.id] = [("Victoires de suite", own, "nombre")]
    return out


def second(NS, a):
    """Each second, for an arena that is awake: who plays, and for how long."""
    return f"execute if score #{a.id}_p mj_n matches 2 run function {NS}:profil/joue_{a.id}"


def write(kit, arenas, games):
    """arenas: number, id, base, placed (the tag of who has a place of ours, or None), race (its record, or None).
    games: id, name, races: [(map, record)]."""
    NS, SNBT = kit.NS, kit.SNBT
    ST = f"{NS}:profil"
    F = lambda name, *lines: kit.W(kit.fn / f"profil/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:profil/{name}"
    grey = lambda text: {"text": text, "color": GREY}
    white = lambda text: {"text": text, "color": "white"}
    flower = {"text": "✿ ", "color": PINK}
    say = lambda *parts: "tellraw @s " + SNBT(["", flower, *parts])
    kept = records(games)
    lines_of = [(g.id, *r) for g in games for r in kept[g.id]]  # each record has its number
    give = lambda name: call(f"succes/{name}")

    # ------------------------------------------------------------------ a game, counted
    for a in arenas:
        i, g, best = a.id, a.base, f"mj_me_{a.base}"
        won = "execute if score #pr_gagne mj_n matches 1 "
        pair = f"score #{i}_prof mj_n matches 2.."
        most = lambda score: f"scoreboard players operation @s {best} > @s {score}"
        L = ["execute unless score @s mj_rang matches 1.. run return run " + call("oublie")]
        if g in TOGETHER:
            # somebody alone who gives up has not played
            L.append(f"execute unless {pair} if score @s mj_rang matches 101 run return run {call('oublie')}")
            L.append("scoreboard players set #pr_gagne mj_n 0")
            out = f"mj_{ {'hanako': 'hn', 'kamikakushi': 'km'}[g] }_sorti"
            L.append(
                f"execute if score @s mj_rang matches 1 if entity @s[tag={out}] run scoreboard players set #pr_gagne mj_n 1"
            )
        else:
            L.append(
                f"execute unless {pair} if score @s mj_rang matches 101 run return run {call('oublie')}"
                if a.race
                else f"execute unless {pair} run return run {call('oublie')}"
            )
            L.append("scoreboard players set #pr_gagne mj_n 0")
            L.append(
                f"execute if score @s mj_rang matches 1 if {pair} run scoreboard players set #pr_gagne mj_n 1"
            )
        L += [
            f"scoreboard players add @s mj_pa_{g} 1",
            f"{won}run scoreboard players add @s mj_vi_{g} 1",
            f"{won}run scoreboard players add @s mj_suite 1",
            # to finish alone is neither a win nor a defeat
            f"execute if score #pr_gagne mj_n matches 0 if {pair} run scoreboard players set @s mj_suite 0",
        ]
        if g in ("tnt_run", "spleef"):
            L += [most("mj_pr_t")]
            L += [f"{won}if score @s mj_effet matches 1.. run {call('fete')}"]
        if g == "tnt_run":
            L += [f"execute if score @s mj_pr_t matches 120.. run {give('volcan')}"]
        if a.race and g == "bateaux":
            L += [f"{won}run {give('capitaine')}"]
        if a.race:  # places go up to 100: 101 did not finish
            clean = {"jump": "sommet", "dropper": "plume", "bateaux": "pilote"}.get(g)
            L += [
                "execute if score @s mj_rang matches ..100 unless score @s mj_pr_faute matches 1.. run "
                + give(clean)
            ] * bool(clean)
        if g == "hide_seek":
            L += [
                most("mj_pr_t"),
                f"{won}if entity @s[tag={a.placed.removesuffix('classe')}cache] run {give('cache')}",
            ]
        if g == "de_a_coudre":
            L += [most("mj_dc_sauts")]
        if g == "block_party":
            L += [most("mj_bp_manche")]
        if g == "murder":
            hero = f"{won}if entity @s[tag=mj_mu_heros] "
            L += [
                f"{hero}run scoreboard players add @s {best} 1",
                f"{hero}if score @s mj_pr_faute matches 1 run {give('fleche')}",
                f"{won}if entity @s[tag=mj_mu_tueur] run {give('lame')}",
            ]
        if g in ("loup_garou", "build_battle"):
            L += [
                f"{won}run scoreboard players add @s mj_pr_suite_{g} 1",
                f"execute if score #pr_gagne mj_n matches 0 run scoreboard players set @s mj_pr_suite_{g} 0",
                most(f"mj_pr_suite_{g}"),
            ]
        if g == "loup_garou":
            L += [
                f"{won}if entity @s[tag=mj_lg_loup] run {give('loup')}",
                f"{won}unless entity @s[tag=mj_lg_loup] run {give('village')}",
            ]
        if g == "build_battle":
            L += [f"{won}run {give('batisseur')}"]
        if g == "pictionary":
            L += [most("mj_pi_pts")]
        if g == "telephone":
            L += [most("mj_te_pts")]
        if g == "imposteur":
            L += [most("mj_im_fait")]
        if g == "peinture":
            L += [most("mj_pe_total")]
        if g == "banniere":
            L += [most("mj_pv_pts")]
        if g in FIGHTS:
            L += [most("mj_pv_tues"), f"execute if score @s mj_pv_tues matches 10.. run {give('dix')}"]
        if g == "bedwars":
            L += [
                f"{won}if score @s mj_eq matches {t} if score #{i}_lit_{t} mj_n matches 1 run {give('lit')}"
                for t in (1, 2, 3, 4)
            ]
        if g == "hikabrain":
            L += [
                f"{won}if score @s mj_eq matches {t} if score #{i}_pts_{3 - t} mj_n matches 0 run {give('muraille')}"
                for t in (1, 2)
            ]
        if g in TOGETHER:
            end, clean = {"hanako": ("ecole", "silence"), "kamikakushi": ("foret", "insaisissable")}[g]
            L += [
                f"{won}unless score @s {best} matches 1.. run scoreboard players operation @s {best} = @s mj_pr_t",
                f"{won}run scoreboard players operation @s {best} < @s mj_pr_t",
                f"{won}run {give(end)}",
                f"{won}unless score @s mj_pr_faute matches 1.. run {give(clean)}",
            ]
        F(f"compte_{i}", *L, call("verifie"), call("oublie"))
        # once a second, while it is played: how many took part, and for how long
        still = {"hide_seek": f",tag={a.placed.removesuffix('classe')}cache"} if g == "hide_seek" else {}
        still |= {"hanako": ",tag=!mj_hn_sorti", "kamikakushi": ",tag=!mj_km_sorti"}
        F(
            f"joue_{i}",
            f"execute store result score #pr_a mj_n if entity @a[tag=mj_vivant_{i}]",
            f"scoreboard players operation #{i}_prof mj_n > #pr_a mj_n",
            f"scoreboard players add @a[tag=mj_vivant_{i}{still.get(g, '')}] mj_pr_t 1",
        )
    F("oublie", "scoreboard players set @s mj_pr_t 0", "scoreboard players set @s mj_pr_faute 0")

    # ------------------------------------------------------------------ what the numbers unlock
    all_played = " ".join(f"if score @s mj_pa_{g.id} matches 1.." for g in games)
    F(
        "verifie",
        *[
            line
            for total, part in (("mj_pa", "mj_pa_"), ("mj_vi", "mj_vi_"))
            for line in (
                f"scoreboard players set @s {total} 0",
                # who never played a game has no score for it
                *[
                    f"execute if score @s {part}{g.id} matches 1.. run scoreboard players operation @s {total} += @s {part}{g.id}"
                    for g in games
                ],
            )
        ],
        f"execute if score @s mj_pa matches 1.. run {give('premiere')}",
        f"execute if score @s mj_pa matches {MANY}.. run {give('habitue')}",
        f"execute if score @s mj_pa matches {MORE}.. run {give('pilier')}",
        f"execute if score @s mj_vi matches {LUCKY}.. run {give('chance')}",
        f"execute if score @s mj_vi matches {LEGEND}.. run {give('legende')}",
        f"execute if score @s mj_suite matches 3.. run {give('serie')}",
        f"execute if score @s mj_vi_spleef matches 5.. run {give('glace')}",
        f"execute {all_played} run {give('curieux')}",
        "execute " + " ".join(f"if score @s mj_vi_{g} matches 1.." for g in PVP) + f" run {give('armes')}",
    )
    link = lambda text, order: {
        "text": text,
        "color": PINK,
        "bold": True,
        "click_event": {"action": "run_command", "command": f"trigger mj_prof set {order}"},
    }
    kit.data(
        "advancement/succes/racine.json",
        {
            "display": {
                "icon": {"id": "minecraft:pink_petals"},
                "title": {"text": "Hanami", "color": PINK},
                "description": "Les succès des mini-jeux",
                "background": "minecraft:block/cherry_planks",
                "show_toast": False,
                "announce_to_chat": False,
            },
            "criteria": {"jamais": {"trigger": "minecraft:impossible"}},
        },
    )
    for k, (name, words, title, what, icon) in enumerate(ACHIEVEMENTS, 1):
        kit.data(
            f"advancement/succes/{name}.json",
            {
                # a page of four rows, like the window
                "parent": f"{NS}:succes/" + ("racine" if k % 7 == 1 else ACHIEVEMENTS[k - 2][0]),
                "display": {
                    "icon": {"id": f"minecraft:{icon}"},
                    "title": words,
                    "description": what,
                    "frame": "goal",
                    "announce_to_chat": False,
                },
                "criteria": {"jamais": {"trigger": "minecraft:impossible"}},
            },
        )
        news = [("Traînée", w) for _, w, _, by in TRAILS if by == name]
        news += [("Effet de victoire", w) for _, w, _, by in EFFECTS if by == name]
        F(
            f"succes/{name}",
            f"execute if entity @s[{has(NS, name)}] run return 0",
            f"advancement grant @s only {NS}:succes/racine",
            f"advancement grant @s only {NS}:succes/{name}",
            "scoreboard players add @s mj_su 1",
            "tellraw @a "
            + SNBT(
                [
                    "",
                    flower,
                    {"selector": "@s", "color": "white"},
                    grey(" débloque le succès "),
                    {
                        "text": words,
                        "color": GOLD,
                        "bold": True,
                        "hover_event": {"action": "show_text", "value": what},
                    },
                ]
            ),
            # the first one is worn at once: that is how one learns that titles exist
            "execute if score @s mj_honneur matches 1.. run "
            + say(grey("Nouveau titre : "), white(title + "  "), link("[Le porter]", TITLE + k)),
            "execute unless score @s mj_honneur matches 1.. run "
            + say(grey("Tu portes maintenant un titre sous ton nom : "), white(title)),
            f"execute unless score @s mj_honneur matches 1.. run {call(f'titre_{k}')}",
            *[say(grey(f"{kind} : "), white(w + "  "), link("[Voir]", REWARDS)) for kind, w in news],
        )

    # ------------------------------------------------------------------ what is worn
    F(
        "nom",  # the title under the name
        "scoreboard players set @s mj_nom 0",
        f"execute if score @s mj_honneur matches {parures.OWN} run return run {call('eclat_0')}",
        *[
            f"execute if score @s mj_honneur matches {k} run return run scoreboard players display numberformat @s mj_nom fixed "
            + SNBT({"text": title, "color": GOLD})
            for k, (_, _, title, _, _) in enumerate(ACHIEVEMENTS, 1)
        ],
        "scoreboard players display numberformat @s mj_nom fixed " + SNBT({"text": FIRST, "color": GREY}),
    )
    closed = lambda by: (
        f"execute unless entity @s[{has(NS, by)}] run return run "
        + say(
            grey("Pas encore débloqué. Il faut le succès "), white(ACHIEVEMENTS[NUMBER[by] - 1][1]), grey(".")
        )
    )
    for k, (name, _, title, _, _) in enumerate(ACHIEVEMENTS, 1):
        F(
            f"titre_{k}",
            closed(name),
            f"execute if score @s mj_honneur matches {k} run return run "
            + say(grey("Tu portes déjà ce titre.")),
            f"scoreboard players set @s mj_honneur {k}",
            call("nom"),
            say(grey("Ton titre : "), {"text": title, "color": GOLD}),
            "playsound item.armor.equip_leather master @s ~ ~ ~ 1 1.2",
        )
    for kind, score, all_of, on, off in (
        ("trainee", "mj_trainee", TRAILS, "Ta traînée : ", "Plus de traînée."),
        ("fete", "mj_effet", EFFECTS, "Ton effet de victoire : ", "Plus d'effet de victoire."),
    ):
        for k, (_, words, _, by) in enumerate(all_of, 1):
            F(
                f"choisit_{kind}_{k}",
                closed(by),
                f"execute store success score #pr_a mj_n if score @s {score} matches {k}",  # a second time: off
                f"scoreboard players set @s {score} {k}",
                f"execute if score #pr_a mj_n matches 1 run scoreboard players set @s {score} 0",
                "execute if score #pr_a mj_n matches 1 run return run " + say(grey(off)),
                say(grey(on), white(words)),
                "playsound block.amethyst_block.chime master @s ~ ~ ~ 1 1.2",
                *([call("fete")] if kind == "fete" else []),  # shown at once
            )
    moving = 'predicate {condition:"entity_properties",entity:"this",predicate:{movement:{speed:{min:1}}}}'
    own_things = parures.write(F, call, say, SNBT, moving)
    walk = {
        "petales": ["particle cherry_leaves ~ ~0.5 ~ 0.25 0.3 0.25 0 1"],
        "lucioles": ["particle firefly ~ ~0.7 ~ 0.4 0.5 0.4 0 1"],
        "erable": ["particle tinted_leaves{color:[0.85,0.25,0.12,1.0]} ~ ~0.5 ~ 0.25 0.3 0.25 0 1"],
        "musique": ["particle note ~ ~0.3 ~ 0.3 0.2 0.3 1 1"],
        "etincelles": ["particle end_rod ~ ~0.15 ~ 0.15 0.05 0.15 0.01 1"],
        "follets": ["particle soul_fire_flame ~ ~0.15 ~ 0.2 0.1 0.2 0.01 1"],
        "flocons": ["particle snowflake ~ ~0.4 ~ 0.25 0.3 0.25 0.01 2"],
    }
    for k, (name, *_) in enumerate(TRAILS, 1):
        F(f"trainee_{k}", *walk[name])
    F(
        "trainee",
        f"execute if score @s mj_trainee matches {parures.OWN} run return run {call('ailes')}",
        f"execute unless {moving} run return 0",
        *[
            f"execute if score @s mj_trainee matches {k} run return run {call(f'trainee_{k}')}"
            for k in range(1, len(TRAILS) + 1)
        ],
    )
    for k, (name, *_) in enumerate(EFFECTS, 1):
        shared, lines = {}, []  # moment by moment: the wave had 1,600 commands to read at each tick
        for when, orders in _moments(show(name)):
            at = f"execute if score @s mj_pr_fete matches {when} run " if when else ""
            if when is None or len(orders) == 1:
                lines += [at + order for order in orders]
                continue
            if tuple(orders) not in shared:
                shared[tuple(orders)] = f"effet_{k}_{len(shared)}"
                F(shared[tuple(orders)], *orders)
            lines.append(at + call(shared[tuple(orders)]))
        F(f"effet_{k}", *lines)
    F(
        "fete",
        "execute if score @s mj_effet matches 1.. run scoreboard players set @s mj_pr_fete " + str(FEAST + 1),
        f"execute if score @s mj_effet matches {parures.OWN} run scoreboard players set @s mj_pr_fete {parures.LENGTH}",
    )
    F(
        "fete_suite",
        "scoreboard players remove @s mj_pr_fete 1",
        *[
            f"execute if score @s mj_effet matches {k} run return run {call(f'effet_{k}')}"
            for k in range(1, len(EFFECTS) + 1)
        ],
        f"execute if score @s mj_effet matches {parures.OWN} run return run {call('sacre')}",
    )

    # ------------------------------------------------------------------ the windows
    F("secondes", "scoreboard players operation #pr_s mj_n = #pr_u mj_n", *_clock(ST, call, hundredths=False))
    F(
        "ticks",
        "scoreboard players operation #pr_c mj_n = #pr_u mj_n",
        "scoreboard players operation #pr_c mj_n %= #20 mj_n",
        "scoreboard players operation #pr_c mj_n *= #5 mj_n",
        "scoreboard players operation #pr_s mj_n = #pr_u mj_n",
        "scoreboard players operation #pr_s mj_n /= #20 mj_n",
        *_clock(ST, call, hundredths=True),
    )
    s = "\u00a0"
    F("ecrit_s", f'$data modify storage {ST} a.r$(k) set value "$(m){s}min{s}$(z)$(s){s}s"')
    F("ecrit_t", f'$data modify storage {ST} a.r$(k) set value "$(m){s}min{s}$(z)$(s),$(y)$(c){s}s"')
    F(
        "ouvre",
        "execute if entity @s[gamemode=spectator] run return run "
        + say(
            grey("On ne clique pas en volant : "), white("/hub"), grey(" d'abord, puis rouvre ton profil.")
        ),
        call("verifie"),
        f"data modify storage {ST} a set value {{"
        + ",".join(f'r{k}:"{soft("à faire")}"' for k in range(1, len(lines_of) + 1))
        + "}",
        *[
            f"execute store result storage {ST} a.{key}{k} int 1 run scoreboard players get @s {score}{g.id}"
            for k, g in enumerate(games, 1)
            for key, score in (("p", "mj_pa_"), ("v", "mj_vi_"))
        ],
        *[
            f"execute store result storage {ST} a.{key} int 1 run scoreboard players get @s {score}"
            for key, score in (("pt", "mj_pa"), ("vt", "mj_vi"), ("su", "mj_su"), ("se", "mj_suite"))
        ],
        *[
            line
            for k, (_, _, score, how) in enumerate(lines_of, 1)
            for line in (
                [
                    f"execute if score @s {score} matches 1.. store result storage {ST} a.r{k} int 1"
                    f" run scoreboard players get @s {score}"
                ]
                if how == "nombre"
                else [
                    f"data modify storage {ST} b set value {{k:{k}}}",
                    f"execute if score @s {score} matches 1.. run scoreboard players operation #pr_u mj_n = @s {score}",
                    f"execute if score @s {score} matches 1.. run {call(how)}",
                ]
            )
        ],
        f'data modify storage {ST} a.ti set value "{soft(FIRST)}"',
        *[
            f'execute if score @s mj_honneur matches {k} run data modify storage {ST} a.ti set value "{soft(title)}"'
            for k, title in (
                *((k, a[2]) for k, a in enumerate(ACHIEVEMENTS, 1)),
                (parures.OWN, parures.TITLE),
            )
        ],
        f"{call('ouvre_profil')} with storage {ST} a",
    )
    argument = lambda keys: " ".join(f"{k}:$({k})" for k in keys)
    F(
        "ouvre_profil",
        "$zmenu open mj_profil @s false "
        + argument(
            [f"{c}{k}" for k in range(1, len(games) + 1) for c in "pv"]
            + [f"r{k}" for k in range(1, len(lines_of) + 1)]
            + ["pt", "vt", "su", "se", "ti"]
        ),
    )
    lit = lambda key, k, name, icon: [
        f"execute if entity @s[{has(NS, name)}] run data modify storage {ST} a merge value"
        f' {{m{key}{k}:"{icon.upper()}",e{key}{k}:"{soft("débloqué")}"}}'
    ]
    empty = lambda key, count: ",".join(
        f'm{key}{k}:"GRAY_DYE",e{key}{k}:"{soft("à débloquer")}"' for k in range(1, count + 1)
    )
    far = {"habitue": ("mj_pa", MANY), "pilier": ("mj_pa", MORE), "chance": ("mj_vi", LUCKY)}
    far |= {"legende": ("mj_vi", LEGEND), "glace": ("mj_vi_spleef", 5), "serie": ("mj_suite", 3)}
    F(
        "succes",
        call("verifie"),
        f"data modify storage {ST} a set value {{" + empty("s", len(ACHIEVEMENTS)) + "}",
        *[
            line
            for k, (name, _, _, _, icon) in enumerate(ACHIEVEMENTS, 1)
            for line in (
                *(
                    [
                        f"execute store result storage {ST} b.a int 1 run scoreboard players get @s {far[name][0]}",
                        f"data modify storage {ST} b.k set value {k}",
                        f"data modify storage {ST} b.n set value {far[name][1]}",
                        f"{call('avance')} with storage {ST} b",
                    ]
                    if name in far
                    else []
                ),
                *lit("s", k, name, icon),
            )
        ],
        *[
            f'execute if score @s mj_honneur matches {k} run data modify storage {ST} a.es{k} set value "{soft("titre porté")}"'
            for k in range(1, len(ACHIEVEMENTS) + 1)
        ],
        f"{call('ouvre_succes')} with storage {ST} a",
    )
    F("avance", f'$data modify storage {ST} a.es$(k) set value "$(a){s}sur{s}$(n)"')
    F(
        "ouvre_succes",
        "$zmenu open mj_profil_succes @s false "
        + argument(f"{c}s{k}" for k in range(1, len(ACHIEVEMENTS) + 1) for c in "me"),
    )
    F(
        "recompenses",
        f"data modify storage {ST} a set value {{"
        + empty("t", len(TRAILS))
        + ","
        + empty("v", len(EFFECTS))
        + "}",
        *[
            line
            for key, score, all_of in (("t", "mj_trainee", TRAILS), ("v", "mj_effet", EFFECTS))
            for k, (_, _, icon, by) in enumerate(all_of, 1)
            for line in (
                *lit(key, k, by, icon),
                f'execute if score @s {score} matches {k} run data modify storage {ST} a.e{key}{k} set value "{soft("en service")}"',
            )
        ],
        f"execute if score @s mj_titre matches 1 run return run {call('parures')}",
        f"{call('ouvre_recompenses')} with storage {ST} a",
    )
    theirs = [
        f"{c}{key}{k}"
        for key, all_of in (("t", TRAILS), ("v", EFFECTS))
        for k in range(1, len(all_of) + 1)
        for c in "me"
    ]
    F("ouvre_recompenses", "$zmenu open mj_profil_recompenses @s false " + argument(theirs))
    F(
        "parures",  # the same window, with three more things
        *[
            line
            for k, score in enumerate(("mj_honneur", "mj_trainee", "mj_effet"), 1)
            for line in (
                f'data modify storage {ST} a.ef{k} set value "{soft("clique pour le mettre")}"',
                f"execute if score @s {score} matches {parures.OWN} run data modify storage {ST} a.ef{k}"
                f' set value "{soft("en service, clique pour l'enlever")}"',
            )
        ],
        f"{call('ouvre_parures')} with storage {ST} a",
    )
    F(
        "ouvre_parures",
        "$zmenu open mj_profil_parures @s false " + argument([*theirs, "ef1", "ef2", "ef3"]),
    )
    F(
        "demande",
        "scoreboard players operation #q mj_n = @s mj_prof",
        "scoreboard players set @s mj_prof 0",
        "scoreboard players enable @s mj_prof",
        *[
            f"execute if score #q mj_n matches {order} run return run {call(run)}"
            for order, run in (
                (OPEN, "ouvre"),
                (SUCCESS, "succes"),
                (REWARDS, "recompenses"),
                *((TITLE + k, f"titre_{k}") for k in range(1, len(ACHIEVEMENTS) + 1)),
                *((TRAIL + k, f"choisit_trainee_{k}") for k in range(1, len(TRAILS) + 1)),
                *((EFFECT + k, f"choisit_fete_{k}") for k in range(1, len(EFFECTS) + 1)),
                (TITLE + parures.OWN, f"titre_{parures.OWN}"),
                (TRAIL + parures.OWN, f"choisit_trainee_{parures.OWN}"),
                (EFFECT + parures.OWN, f"choisit_fete_{parures.OWN}"),
            )
        ],
    )
    F(
        "importe",  # by MineControl, at each start: the rounds it kept; never less than what the game counted
        *[
            line
            for g in games
            for key, score in (("p", "mj_pa_"), ("v", "mj_vi_"))
            for line in (
                f"$scoreboard players set #pr_i mj_n $({g.id}_{key})",
                f"$scoreboard players operation $(nom) {score}{g.id} > #pr_i mj_n",
            )
        ],
    )
    # in the lobby, nothing is being played: no mark stays from a game cut short
    F(
        "seconde",
        "scoreboard players enable @a mj_prof",
        *own_things["second"],
        # The line under the names lifts them, even when it is empty: none while players fight
        "execute store result score #combat mj_n if entity @a[tag=mj_pv]",
        "execute if score #combat mj_n matches 2.. run scoreboard objectives setdisplay below_name",
        "execute unless score #combat mj_n matches 2.. run scoreboard objectives setdisplay below_name mj_nom",
        f"execute as @a unless score @s mj_nom matches 0 run {call('nom')}",
        *[
            f"execute as @a[scores={{{mark}=1..}}] unless score @s mj_lieu matches 1.. run {call('oublie')}"
            for mark in ("mj_pr_t", "mj_pr_faute")
        ],
    )
    own = sorted({score for _, _, score, _ in lines_of if score.startswith("mj_me_")})
    return dict(
        tick=[
            f"execute as @a[scores={{mj_prof=1..}}] at @s run {call('demande')}",
            "execute as @a[scores={mj_trainee=1..},gamemode=!spectator] unless score @s mj_lieu matches 1.. at @s run "
            + call("trainee"),
            f"execute as @a[scores={{mj_pr_fete=1..}}] at @s run {call('fete_suite')}",
            *own_things["tick"],
        ],
        second=[call("seconde")],
        load=[
            "scoreboard objectives add mj_prof trigger",
            *own_things["load"],
            *(
                f"scoreboard objectives add {k} dummy"
                for k in (
                    *("mj_pr_t", "mj_pr_faute", "mj_pr_fete", "mj_pa", "mj_vi", "mj_su", "mj_suite"),
                    *(
                        "mj_honneur",
                        "mj_trainee",
                        "mj_effet",
                        "mj_pr_avant",
                        "mj_pr_suite_loup_garou",
                        "mj_pr_suite_build_battle",
                    ),
                    *(f"{part}{g.id}" for g in games for part in ("mj_pa_", "mj_vi_")),
                    *own,
                )
            ),
            'scoreboard objectives add mj_nom dummy ""',
            "scoreboard objectives modify mj_nom numberformat blank",
            "scoreboard objectives setdisplay below_name mj_nom",
            "scoreboard players reset * mj_nom",  # written again within a second: a title may have changed
        ],
    )


def _clock(ST, call, hundredths):
    """#pr_s seconds (and #pr_c hundredths) into minutes and seconds of two digits, for « ecrit_ »."""
    keys = "msc" if hundredths else "ms"
    return [
        "scoreboard players operation #pr_m mj_n = #pr_s mj_n",
        "scoreboard players operation #pr_m mj_n /= #60 mj_n",
        "scoreboard players operation #pr_s mj_n %= #60 mj_n",
        *[
            f"execute store result storage {ST} b.{k} int 1 run scoreboard players get #pr_{k} mj_n"
            for k in keys
        ],
        *[
            line
            for zero, k in (("z", "s"), ("y", "c"))
            if k in keys
            for line in (
                f'data modify storage {ST} b.{zero} set value ""',
                f'execute if score #pr_{k} mj_n matches ..9 run data modify storage {ST} b.{zero} set value "0"',
            )
        ],
        f"{call('ecrit_t' if hundredths else 'ecrit_s')} with storage {ST} b",
    ]


def _moments(lines):
    """The orders of an effect by the moment when they are given; None: at each tick."""
    found = {}
    for line in lines:
        at = re.fullmatch(r"execute if score @s mj_pr_fete matches (\d+) run (.*)", line)
        found.setdefault(at and at[1], []).append(at[2] if at else line)
    return found.items()


def show(name):
    """The lines of a victory effect, run each tick while the score goes down from FEAST to 0."""
    now = lambda k: f"execute if score @s mj_pr_fete matches {FEAST - k} run "
    ring = lambda r, count, turn=0.0: [
        (r * math.cos(turn + math.tau * a / count), r * math.sin(turn + math.tau * a / count))
        for a in range(count)
    ]
    near = lambda what, volume, pitch: f"playsound {what} master @a[distance=..32] ~ ~ ~ {volume} {pitch}"
    if name == "pluie":
        return [
            now(0) + near("block.cherry_leaves.place", 1.5, 0.8),
            *[
                now(k) + near("block.note_block.chime", 1, p)
                for k, p in ((2, 1), (10, 1.26), (18, 1.5), (26, 2))
            ],
            "particle cherry_leaves ~ ~4.5 ~ 2.6 0.8 2.6 0 14",
        ]
    if name == "feu":
        L = []
        for k, (x, y, z) in enumerate(((0, 6, 0), (4, 7, 2), (-4, 6, 3), (2, 8, -4), (-3, 7, -3), (0, 9, 0))):
            at = f"~{x} ~{y} ~{z}"
            L += [
                now(12 * k) + near("entity.firework_rocket.launch", 1, 1),
                now(12 * k + 6) + f"particle firework {at} 0 0 0 0.22 90",
                now(12 * k + 6) + f"particle cherry_leaves {at} 1.6 1.2 1.6 0 30",
                now(12 * k + 6) + near("entity.firework_rocket.blast", 1.4, 1),
                now(12 * k + 14) + near("entity.firework_rocket.twinkle", 1, 1),
            ]
        return L
    if name == "vague":
        L = [now(k) + near("entity.player.splash.high_speed", 1, 0.8) for k in (0, 40)]
        for k in range(FEAST):
            r = 0.6 + (k % 40) * 0.13
            high = 1.6 * math.sin(math.pi * (k % 40) / 40)
            L += [
                now(k) + f"particle {what} ~{x:.2f} ~{high + up:.2f} ~{z:.2f} 0.1 0.1 0.1 0 {count}"
                for x, z in ring(r, 10, 0.3 * (k % 2))
                for what, up, count in (("splash", 0.2, 5), ("bubble_pop", 0, 1))
            ]
        return L
    if name == "dragon":
        gold = "dust{color:[1.0,0.76,0.25],scale:1.6}"
        L = [
            now(0) + near("entity.ender_dragon.flap", 1, 0.7),
            now(8) + near("entity.ender_dragon.growl", 0.6, 1.5),
        ]
        for k in range(FEAST):  # it climbs in a spiral, its body behind its head
            for behind in range(0, 9, 2):
                t = max(0, k - behind)
                turn, r, y = 0.32 * t, 1.7 - 0.008 * t, 0.2 + 0.075 * t
                x, z = r * math.cos(turn), r * math.sin(turn)
                L.append(
                    now(k)
                    + f"particle {gold} ~{x:.2f} ~{y:.2f} ~{z:.2f} 0.06 0.06 0.06 0 {4 if behind else 9}"
                )
            L.append(now(k) + f"particle flame ~{x:.2f} ~{y:.2f} ~{z:.2f} 0.05 0.05 0.05 0.01 1")
        return L + [now(FEAST - 1) + "particle firework ~ ~6.2 ~ 0 0 0 0.2 80"]
    if name == "eclipse":
        L = [
            now(0) + near("block.beacon.deactivate", 1.2, 0.6),
            now(40) + near("block.bell.resonate", 1.2, 0.6),
        ]
        for k in range(0, FEAST, 2):
            L += [
                now(k) + f"particle {what} ~{x:.2f} ~3.4 ~{z:.2f} {spread} 0 {count}"
                for what, r, spread, count in (
                    ("squid_ink", 0.5, "0.25 0.1 0.25", 2),
                    ("dust{color:[1.0,0.62,0.28],scale:1.3}", 1.35, "0.04 0.04 0.04", 2),
                )
                for x, z in ring(r, 8, 0.1 * k)
            ]
        return L + ["particle reverse_portal ~ ~1 ~ 0.7 0.9 0.7 0.02 6"]
    if name == "lanternes":
        L = [now(k) + near("block.lantern.place", 1, 0.8 + 0.01 * k) for k in range(0, FEAST, 13)]
        for k in range(FEAST):  # six of them, one after the other, that go up as they turn
            for n in range(6):
                t = k - 6 * n
                if t < 0:
                    continue
                turn = math.tau * n / 6 + 0.03 * t
                x, z, y = 1.9 * math.cos(turn), 1.9 * math.sin(turn), 0.4 + 0.085 * t
                L.append(
                    now(k)
                    + f"particle dust{{color:[1.0,0.55,0.2],scale:2.2}} ~{x:.2f} ~{y:.2f} ~{z:.2f} 0.08 0.12 0.08 0 4"
                )
                if k % 3 == 0:
                    L.append(now(k) + f"particle small_flame ~{x:.2f} ~{y:.2f} ~{z:.2f} 0.02 0.02 0.02 0 1")
        return L
    raise KeyError(name)


# ---------------------------------------------------------------------- the menu plugin
def commands(NS):
    return {
        "profil": {
            "command": "profil",
            "aliases": ["succes", "stats"],
            "actions": [
                {
                    "type": "console_command",
                    "commands": [f"execute as %player% at @s run function {NS}:profil/ouvre"],
                }
            ],
        }
    }


ITEM = {
    "material": "BOOK",
    "amount": 1,
    "slot": 2,
    "glow": True,
    "cooldown": 0,
    "display_name": "<#ffd166><b>Mon profil</b> <gray>(clic droit)",
    "lore": ["<gray>Tes parties, tes succès et tes récompenses"],
    "actions": ["[COMMAND] profil"],
}


def windows(frame, small, games):
    """games: id, name, icon, hexa, races, in the order of « write »."""
    arg = lambda key: f"%zmenu_argument_{key}%"
    click = {"sound": "UI_BUTTON_CLICK"}
    order = lambda value: [
        {"type": "close"},
        {"type": "player_command", "commands": [f"trigger mj_prof set {value}"]},
    ]
    flags = ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"]
    slot = lambda at: 9 * at[0] + at[1]
    kept, number = records(games), 0
    it = {
        "joueur": {
            "slot": 4,
            "item": {
                "playerHead": "%player%",
                "name": f"<{PINK}><b>%player%</b>",
                "lore": [
                    f"<{GOLD}>{arg('ti')}",
                    "",
                    f"<gray>Parties : <white>{arg('pt')}",
                    f"<gray>Victoires : <white>{arg('vt')}",
                    f"<gray>Victoires de suite : <white>{arg('se')}",
                    f"<gray>Succès : <white>{arg('su')} sur {len(ACHIEVEMENTS)}",
                ],
            },
        }
    }
    for k, (g, at) in enumerate(zip(games, GAMES_AT, strict=False), 1):
        lore = ["", f"<gray>Parties : <white>{arg(f'p{k}')}", f"<gray>Victoires : <white>{arg(f'v{k}')}"]
        for words, _, _ in kept[g.id]:
            number += 1
            lore.append(f"<gray>{words} : <{GOLD}>{arg(f'r{number}')}")
        it[g.id] = {
            "slot": slot(at),
            "item": {
                "material": g.icon.upper(),
                "name": f"<{g.hexa}><b>{small(g.name)}</b>",
                "flags": flags,
                "lore": lore,
            },
        }
    assert len(games) <= len(GAMES_AT)
    for at, columns, name, col, lines, value in (
        ((4, 0), 4, "succès", GOLD, ["Ceux que tu as, et les titres", "qu'ils donnent"], SUCCESS),
        ((4, 4), 5, "récompenses", PINK, ["Traînées et effets de victoire"], REWARDS),
    ):
        it[name] = {
            "slots": fenetres.spread(at, columns, 1),
            "item": fenetres.unseen(f"<{col}><b>{small(name)}</b>", [f"<gray>{line}" for line in lines]),
            **click,
            "actions": order(value),
        }
    draw = lambda text: fenetres.profile(text, GAMES_AT[: len(games)])
    out = {"profil": {"size": 45, "name": frame("profil", draw, "ton profil", "#ffd9ea"), "items": it}}

    back = {
        "slots": fenetres.spread((5, 2), 5, 1),
        "item": fenetres.unseen(f"<#c77dff><b>{small('retour')}</b>", ["<gray>Ton profil"]),
        **click,
        "actions": order(OPEN),
    }
    it = {
        name: {
            "slot": slot(at),
            "item": {
                "material": arg(f"ms{k}"),
                "name": f"<{GOLD}><b>{words}</b>",
                "flags": flags,
                "lore": [
                    *("<gray>" + line for line in fenetres.lore(what)),
                    "",
                    f"<gray>Titre : <white>{title}",
                    *(f"<gray>Traînée : <white>{w}" for _, w, _, by in TRAILS if by == name),
                    *(f"<gray>Effet de victoire : <white>{w}" for _, w, _, by in EFFECTS if by == name),
                    "",
                    f"<{PINK}>{arg(f'es{k}')}",
                ],
            },
            **click,
            "actions": order(TITLE + k),
        }
        for k, ((name, words, title, what, _), at) in enumerate(zip(ACHIEVEMENTS, SQUARES, strict=True), 1)
    }
    draw = lambda text: fenetres.achievements(text, SQUARES)
    out["profil_succes"] = {
        "size": 54,
        "name": frame("profil_succes", draw, "tes succès", "#ffd9ea"),
        "items": it | {"retour": back},
    }
    it = {}
    for key, kind, all_of, places, base in (
        ("t", "Traînée, dans le hub", TRAILS, TRAILS_AT, TRAIL),
        ("v", "Quand tu gagnes une partie", EFFECTS, EFFECTS_AT, EFFECT),
    ):
        for k, ((name, words, _, by), at) in enumerate(zip(all_of, places, strict=True), 1):
            it[f"{key}_{name}"] = {
                "slot": slot(at),
                "item": {
                    "material": arg(f"m{key}{k}"),
                    "name": f"<{GOLD}><b>{words}</b>",
                    "flags": flags,
                    "lore": [
                        f"<gray>{kind}",
                        f"<gray>Succès : <white>{ACHIEVEMENTS[NUMBER[by] - 1][1]}",
                        "",
                        f"<{PINK}>{arg(f'e{key}{k}')}",
                    ],
                },
                **click,
                "actions": order(base + k),
            }
    draw = lambda text: fenetres.rewards(text, TRAILS_AT, EFFECTS_AT)
    out["profil_recompenses"] = {
        "size": 54,
        "name": frame("profil_recompenses", draw, "récompenses", "#ffd9ea"),
        "items": it | {"retour": back},
    }
    own = {
        f"fondateur_{k}": {
            "slot": slot(at),
            "item": {
                "material": icon.upper(),
                "name": f"<{GOLD}><b>{words}</b>",
                "flags": flags,
                "glow": True,
                "lore": [
                    f"<gray>{kind}",
                    *("<gray>" + line for line in fenetres.lore(what)),
                    "<gray>Réservé au fondateur",
                    "",
                    f"<{PINK}>{arg(f'ef{k}')}",
                ],
            },
            **click,
            "actions": order(base + parures.OWN),
        }
        for k, (at, icon, words, kind, what, base) in enumerate(
            zip(
                parures.PLACES,
                parures.ICONS,
                (parures.TITLE, parures.TRAIL, parures.EFFECT),
                ("Titre, sous ton nom", "Traînée, dans le hub", "Quand tu gagnes une partie"),
                (
                    "Des lettres d'or où passe une lumière",
                    "De grandes ailes de feu, qui battent quand tu cours et quand tu voles",
                    "Une couronne d'or descend du ciel entre deux dragons",
                ),
                (TITLE, TRAIL, EFFECT),
                strict=True,
            ),
            1,
        )
    }
    draw = lambda text: fenetres.rewards(text, TRAILS_AT, EFFECTS_AT, parures.PLACES)
    out["profil_parures"] = {
        "size": 54,
        "name": frame("profil_parures", draw, "récompenses", "#ffd9ea"),
        "items": it | own | {"retour": back | {"slots": fenetres.spread((5, 0), 3, 1)}},
    }
    return out
