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
from types import SimpleNamespace

from jeux.liste import FAMILIES
from lobby import pages as catalogue_pages
from lobby import parures
from rendu import pieces
from rendu.cadre import CLOSE, GREEN, MAUVE, SNOW, Window, arg, banner_of, command, lore, of_game, says, shared
from rendu.fenetres import soft
from rendu.pieces import SLOT

OPEN, SUCCESS, REWARDS = (
    1,
    2,
    3,
)  # the orders of the trigger mj_prof, then 100 + a title, 200 + a trail, 300 + an effect
TITLE, TRAIL, EFFECT, PAGE = 100, 200, 300, 400  # the last one: a page of all the games
SUCCESS_PAGE = 900  # + a page of the achievements with their names
VIEW = 700  # + 3 for each page where all of them are seen at once, + what is kept: everything, what one has, what one lacks
FAMILY, A_FAMILY = 10_000, 1000  # + so many numbers for each family, + a page: more than the 999 arenas can fill
PINK, GOLD, GREY = "#ff9ecf", "#ffd166", "gray"
FLAGS = ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"]
FIRST = "En balade"  # the title of who has none yet
PVP = (
    "bedwars",
    "rush",
    "tours",
    "hikabrain",
    "towers",
)  # those of an achievement: later games do not change it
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
# the picture of each one: of a game (jeux/<id>/images/icone.png), of images/, or a pill of hud.py in relief
PICTURES = {
    **{"premiere": "recompenses/lanternes", "habitue": "recompenses/petales", "pilier": "icones/titre_lanterne", "chance": "icones/de"},
    **{"legende": "icones/couronne", "serie": "recompenses/feu", "curieux": "icones/boussole", "volcan": "tnt_run", "glace": "spleef"},
    **{"goutte": "de_a_coudre", "sommet": "jump", "plume": "icones/onglet_course", "cache": "hide_seek", "batisseur": "build_battle"},
    **{"lame": "murder", "fleche": "icones/oeil", "loup": "loup_garou", "village": "cloche", "lit": "bedwars", "muraille": "hikabrain"},
    **{"dix": "icones/epees", "armes": "icones/medaille", "ecole": "hanako", "silence": "fantome", "foret": "kamikakushi"},
    **{"insaisissable": "recompenses/follets", "capitaine": "bateaux", "pilote": "recompenses/flocons"},
}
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
# those that count something: the score, and how many it takes
FAR = {"habitue": ("mj_pa", MANY), "pilier": ("mj_pa", MORE), "chance": ("mj_vi", LUCKY)}
FAR |= {"legende": ("mj_vi", LEGEND), "glace": ("mj_vi_spleef", 5), "serie": ("mj_suite", 3)}
GAMES_AT = [(r, c) for r in (1, 2, 3) for c in range(9)]
pages = lambda games: [games[k : k + len(GAMES_AT)] for k in range(0, max(1, len(games)), len(GAMES_AT))]
ALL_AT = [(r, c) for r in (1, 2, 3, 4) for c in range(2, 9)]  # the achievements, all at once: 28 on a page
KEPT = (  # what is kept of them: the order is the one of the numbers after VIEW
    ("tous", "coupe", "Tous", "Gagnés ou non"),
    ("gagnes", "coche", "Débloqués", "Seulement ceux que tu as"),
    ("manquants", "cadenas", "À débloquer", "Seulement ceux qui te manquent"),
)
TRAILS_AT = [(1, c) for c in range(1, 8)]
EFFECTS_AT = [(3, c) for c in (1, 2, 3, 5, 6, 7)]
named = lambda name, page: name if page == 1 else f"{name}_{page}"


def stats(games):
    """The pages of the games of a family: (order, family, page, how many of them, its games), five on each."""
    out = []
    for f, family in enumerate(FAMILIES):
        mine = [g for g in games if g.family == family]
        cut = [mine[k : k + 5] for k in range(0, len(mine), 5)]
        out += [(FAMILY + A_FAMILY * f + n, family, n, len(cut), some) for n, some in enumerate(cut, 1)]
    return out


def answers(games):
    """What the trigger mj_prof asks for: (its value, the function that answers)."""
    out = [
        (OPEN, "ouvre"),
        *((PAGE + k, f"tous_{k}") for k in range(1, len(pages(games)) + 1)),
        *((value, f"famille_{value}") for value, *_ in stats(games)),
        *((view(p, kept), f"vue_{p}_{kept}") for p in range(1, len(views()) + 1) for kept in range(len(KEPT))),
        *((SUCCESS_PAGE + k, f"succes_{k}") for k in range(1, len(success_pages()) + 1)),
        (REWARDS, "recompenses"),
        *((TITLE + k, f"titre_{k}") for k in range(1, len(ACHIEVEMENTS) + 1)),
        *((TRAIL + k, f"choisit_trainee_{k}") for k in range(1, len(TRAILS) + 1)),
        *((EFFECT + k, f"choisit_fete_{k}") for k in range(1, len(EFFECTS) + 1)),
        (TITLE + parures.OWN, f"titre_{parures.OWN}"),
        (TRAIL + parures.OWN, f"choisit_trainee_{parures.OWN}"),
        (EFFECT + parures.OWN, f"choisit_fete_{parures.OWN}"),
    ]
    taken = [value for value, _ in out]
    assert len(set(taken)) == len(taken), "two orders of mj_prof have the same number"
    return out


def success_pages(each=4):
    """So many achievements on each, with their numbers."""
    all_of = list(enumerate(ACHIEVEMENTS, 1))
    return [all_of[k : k + each] for k in range(0, len(all_of), each)]


views = lambda: success_pages(len(ALL_AT))
view = lambda page, kept=0: VIEW + 3 * (page - 1) + kept if page > 1 or kept else SUCCESS


def picture_of(name, side=28):
    """The picture of an achievement, in a square of so many texels."""
    from PIL import Image

    where = PICTURES[name]
    file = of_game(where, "icone")
    art = pieces.image(file or where) if file or "/" in where else pieces.relief(where, 1)
    if max(art.size) > side:
        by = side / max(art.size)
        solid = art.convert("RGBa").resize([max(1, round(n * by)) for n in art.size], Image.LANCZOS).convert("RGBA")
        solid.putalpha(solid.getchannel("A").point(lambda v: 255 * (v > 110)))
        art = solid
    out = pieces.blank(side, side)
    out.alpha_composite(art, ((side - art.width) // 2, (side - art.height) // 2))
    return out


has = lambda NS, name: f"advancements={{{NS}:succes/{name}=true}}"


def counted(NS, i):
    """The line of soiree/x_i that counts the game of who leaves it."""
    return f"$execute as @a[name=$(nom),tag=mj_vivant_{i}] at @s run function {NS}:profil/compte_{i}\n"


def feast(NS, a):
    """At the end of a game with places of our own: its winners, with the effect they chose."""
    if a.placed is None or a.together:  # it would spoil the end of a horror game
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
        else:
            words, kind = g.record
            out[g.id] = [(words, own, kind)]
    return out


def second(NS, a):
    """Each second, for an arena that is awake: who plays, and for how long."""
    return f"execute if score #{a.id}_p mj_n matches 2 run function {NS}:profil/joue_{a.id}"


def write(kit, arenas, games):
    """arenas: number, id, base, placed (the tag of who has a place of ours, or None), race (its record, or None), together,
    sheet, offers (what its rules count: « profile », or None). games: id, name, races: [(map, record)], record."""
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
        L = [
            f"function {NS}:menu/recent {{n:{1 + [o.id for o in games].index(g)}}}",  # for the home of the compass
            "execute unless score @s mj_rang matches 1.. run return run " + call("oublie"),
        ]
        if a.together:
            # somebody alone who gives up has not played
            L.append(f"execute unless {pair} if score @s mj_rang matches 101 run return run {call('oublie')}")
            L.append("scoreboard players set #pr_gagne mj_n 0")
            L.append(
                f"execute if score @s mj_rang matches 1 if entity @s[tag={a.together}] run scoreboard players set #pr_gagne mj_n 1"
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
        if a.offers:
            streak = f"mj_pr_suite_{g}"
            L += a.offers(
                a.sheet,
                SimpleNamespace(
                    won=won,
                    give=give,
                    most=most,
                    feast=f"{won}if score @s mj_effet matches 1.. run {call('fete')}",
                    # places go up to 100: 101 did not finish
                    faultless=lambda name: (
                        "execute if score @s mj_rang matches ..100 unless score @s mj_pr_faute matches 1.. run "
                        + give(name)
                    ),
                    streak=[
                        f"{won}run scoreboard players add @s {streak} 1",
                        f"execute if score #pr_gagne mj_n matches 0 run scoreboard players set @s {streak} 0",
                        most(streak),
                    ],
                    fights=[
                        most("mj_pv_tues"),
                        f"execute if score @s mj_pv_tues matches 10.. run {give('dix')}",
                    ],
                    escaped=lambda end, clean: [
                        f"{won}unless score @s {best} matches 1.. run scoreboard players operation @s {best} = @s mj_pr_t",
                        f"{won}run scoreboard players operation @s {best} < @s mj_pr_t",
                        f"{won}run {give(end)}",
                        f"{won}unless score @s mj_pr_faute matches 1.. run {give(clean)}",
                    ],
                ),
            )
        F(f"compte_{i}", *L, call("verifie"), call("oublie"))
        # once a second, while it is played: how many took part, and for how long
        still = a.sheet.get("lasts", "")
        F(
            f"joue_{i}",
            f"execute store result score #pr_a mj_n if entity @a[tag=mj_vivant_{i}]",
            f"scoreboard players operation #{i}_prof mj_n > #pr_a mj_n",
            f"scoreboard players add @a[tag=mj_vivant_{i}{still and ',' + still}] mj_pr_t 1",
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
    rank = {g.id: k for k, g in enumerate(games, 1)}
    argument = lambda keys: " ".join(f"{k}:$({k})" for k in keys)
    flying = "execute if entity @s[gamemode=spectator] run return run " + say(
        grey("On ne clique pas en volant : "),
        white("/hub"),
        grey(" d'abord, puis rouvre ton profil."),
    )

    def digits(key, score):
        """A number for a window, and how many digits it has: what is drawn after it must know where it ends."""
        return [
            f"execute store result storage {ST} a.{key} int 1 run scoreboard players get @s {score}",
            *[
                f"execute if score @s {score} matches {10 ** (n - 1)}.. run data modify storage {ST} a.l{key} set value {n}"
                for n in range(2, 6)
            ],
        ]

    def told(name, file, some, more=(), drawn=True):
        """The games « some » in a window: each one only reads the scores of its own games. more: (arguments, lines);
        drawn: the numbers are in the picture, not only under the mouse."""
        mine = [(k, *line) for k, line in enumerate(lines_of, 1) if line[0] in {g.id for g in some}]
        counts = [(f"{key}{rank[g.id]}", f"{score}{g.id}") for g in some for key, score in (("p", "mj_pa_"), ("v", "mj_vi_"))]
        numbers, lines = more or ([], [])
        known = [*(f"l{key}:1" for key, _ in counts if drawn), *(f'r{k}:"{soft("à faire")}"' for k, *_ in mine)]
        F(
            name,
            flying,
            call("verifie"),
            f"data modify storage {ST} a set value {{{','.join(known)}}}",
            *[line for key, score in counts for line in digits(key, score)[: None if drawn else 1]],
            *[
                line
                for k, _, _, score, how in mine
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
            *lines,
            f"{call(f'{name}_profil')} with storage {ST} a",
        )
        F(
            f"{name}_profil",
            f"$zmenu open mj_{file} @s false "
            + argument([key for key, _ in counts] + [f"l{key}" for key, _ in counts if drawn] + [f"r{k}" for k, *_ in mine] + numbers),
        )

    totals = (("pt", "mj_pa"), ("vt", "mj_vi"), ("su", "mj_su"), ("se", "mj_suite"))
    told(
        "ouvre",
        "profil",
        [],
        (
            [*(key for key, _ in totals), "lpt", "lvt", "ti", "tt", "jf", "jn", "nom"],
            [
                f'data modify storage {ST} a merge value {{lpt:1,lvt:1,tt:0,nom:"{soft("Tes parties")}"}}',
                *[line for key, score in totals[:2] for line in digits(key, score)],
                *[f"execute store result storage {ST} a.{key} int 1 run scoreboard players get @s {score}" for key, score in totals[2:]],
                f"execute if score @s mj_honneur matches 1.. store result storage {ST} a.tt int 1 run scoreboard players get @s mj_honneur",
                # the game they played most: its number, 0 for who has not played; two that are equal: the first one
                "scoreboard players set #pr_a mj_n 0",
                "scoreboard players set #pr_s mj_n 0",
                *[
                    line
                    for g in games
                    for line in (
                        f"execute if score @s mj_pa_{g.id} > #pr_s mj_n run scoreboard players set #pr_a mj_n {rank[g.id]}",
                        f"execute if score @s mj_pa_{g.id} > #pr_s mj_n run scoreboard players operation #pr_s mj_n = @s mj_pa_{g.id}",
                    )
                ],
                f"execute store result storage {ST} a.jf int 1 run scoreboard players get #pr_a mj_n",
                f"execute store result storage {ST} a.jn int 1 run scoreboard players get #pr_s mj_n",
                f'data modify storage {ST} a.ti set value "{soft(FIRST)}"',
                *[
                    f'execute if score @s mj_honneur matches {k} run data modify storage {ST} a.ti set value "{soft(title)}"'
                    for k, title in (
                        *((k, a[2]) for k, a in enumerate(ACHIEVEMENTS, 1)),
                        (parures.OWN, parures.TITLE),
                    )
                ],
                f"execute unless score @s mj_num matches 1.. run function {NS}:groupe/numero",
                f"execute store result storage {ST} b.id int 1 run scoreboard players get @s mj_num",
                f"{call('nom')} with storage {ST} b",
            ],
        ),
    )
    F(
        "nom",
        f"$execute unless data storage {NS}:joueurs p$(id).nom run function {NS}:menu/nomme {{id:$(id)}}",
        f"$data modify storage {ST} a.nom set from storage {NS}:joueurs p$(id).nom",
    )
    for page, some in enumerate(pages(games), 1):
        told(f"tous_{page}", named("profil_tous", page), some, drawn=False)
    for order, family, page, _, some in stats(games):
        told(f"famille_{order}", named(f"profil_{family}", page), some)

    # what one has and what one wears: 0 locked, 1 unlocked, 2 worn
    def states(key, score, all_of):
        """all_of: number -> the achievement that unlocks it."""
        return [
            line
            for k, name in all_of.items()
            for line in (
                f"execute if entity @s[{has(NS, name)}] run data modify storage {ST} a.{key}{k} set value 1",
                f"execute if score @s {score} matches {k} run data modify storage {ST} a.{key}{k} set value 2",
            )
        ]

    nothing = lambda key, numbers: ",".join(f"{key}{k}:0" for k in numbers)

    def progress(some):
        """How many of them one has, and how far one is for those that count something."""
        return [
            f"execute store result storage {ST} a.su int 1 run scoreboard players get @s mj_su",
            *[
                line
                for k, a in some
                if a[0] in FAR
                for line in (
                    "scoreboard players set #pr_s mj_n 0",  # who never won has no score yet
                    f"execute if score @s {FAR[a[0]][0]} matches 1.. run scoreboard players operation #pr_s mj_n = @s {FAR[a[0]][0]}",
                    f"execute if score #pr_s mj_n matches {FAR[a[0]][1]}.. run scoreboard players set #pr_s mj_n {FAR[a[0]][1]}",
                    f"execute store result storage {ST} a.a{k} int 1 run scoreboard players get #pr_s mj_n",
                )
            ],
        ]

    def told_of(some, *more):
        return argument(["su", *more, *(f"s{k}" for k, _ in some), *(f"a{k}" for k, a in some if a[0] in FAR)])

    for page, some in enumerate(success_pages(), 1):
        mine = {k: a[0] for k, a in some}
        F(
            f"succes_{page}",
            call("verifie"),
            f"data modify storage {ST} a set value {{{nothing('s', mine)},su:0}}",
            *progress(some),
            *states("s", "mj_honneur", mine),
            f"{call(f'succes_{page}_ouvre')} with storage {ST} a",
        )
        F(f"succes_{page}_ouvre", f"$zmenu open mj_{named('profil_succes', page)} @s false " + told_of(some))
    # all of them at once: 3 is the state of what is not kept, whose place stays empty
    for page, some in enumerate(views(), 1):
        mine = {k: a[0] for k, a in some}
        for kept, state in enumerate((0, 3, 0)):
            F(
                f"vue_{page}_{kept}",
                call("verifie"),
                f"data modify storage {ST} a set value {{{','.join(f's{k}:{state}' for k in mine)},su:0,fi:{kept}}}",
                *progress(some),
                *(
                    [f"execute if entity @s[{has(NS, name)}] run data modify storage {ST} a.s{k} set value 3" for k, name in mine.items()]
                    if kept == 2
                    else states("s", "mj_honneur", mine)
                ),
                f"{call(f'vue_{page}_ouvre')} with storage {ST} a",
            )
        F(f"vue_{page}_ouvre", f"$zmenu open mj_{named('profil_vue', page)} @s false " + told_of(some, "fi"))
    worn = (("t", "mj_trainee", TRAILS), ("v", "mj_effet", EFFECTS))
    theirs = [f"{key}{k}" for key, _, all_of in worn for k in range(1, len(all_of) + 1)] + ["tn", "vn"]
    F(
        "recompenses",
        call("verifie"),
        f"data modify storage {ST} a set value {{{','.join(nothing(key, range(1, len(all_of) + 1)) for key, _, all_of in worn)},tn:0,vn:0}}",
        *[line for key, score, all_of in worn for line in states(key, score, {k: one[3] for k, one in enumerate(all_of, 1)})],
        *[
            f"execute if score @s {score} matches 1.. store result storage {ST} a.{key}n int 1 run scoreboard players get @s {score}"
            for key, score, _ in worn
        ],
        f"execute if score @s mj_titre matches 1 run return run {call('parures')}",
        f"{call('ouvre_recompenses')} with storage {ST} a",
    )
    F("ouvre_recompenses", "$zmenu open mj_profil_recompenses @s false " + argument(theirs))
    F(
        "parures",  # the same window, with three more things
        f"data modify storage {ST} a merge value {{f1:1,f2:1,f3:1}}",
        *[
            f"execute if score @s {score} matches {parures.OWN} run data modify storage {ST} a.f{k} set value 2"
            for k, score in enumerate(("mj_honneur", "mj_trainee", "mj_effet"), 1)
        ],
        f"{call('ouvre_parures')} with storage {ST} a",
    )
    F("ouvre_parures", "$zmenu open mj_profil_parures @s false " + argument([*theirs, "f1", "f2", "f3"]))
    F(
        "demande",
        "scoreboard players operation #q mj_n = @s mj_prof",
        "scoreboard players set @s mj_prof 0",
        "scoreboard players enable @s mj_prof",
        *[
            f"execute if score #q mj_n matches {order} run return run {call(run)}"
            for order, run in answers(games)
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


def windows(make, games):
    """make(name, title without the pack, rows): a new window; games: id, name, icon, hexa, family, pill, races, in the order of
    « write »."""
    order = lambda value: [CLOSE, command(f"trigger mj_prof set {value}")]
    tip = Window.tip
    kept, rank = records(games), {g.id: k for k, g in enumerate(games, 1)}
    first = {}  # game -> the number of its first record
    for g in games:
        first[g.id] = 1 + sum(len(kept[o.id]) for o in games[: rank[g.id] - 1])
    to_profile = lambda: catalogue_pages.back("Ton profil", order(OPEN))
    out = {}

    def about(g):
        k = rank[g.id]
        return [
            "",
            f"<gray>Parties : <white>{arg(f'p{k}')}",
            f"<gray>Victoires : <white>{arg(f'v{k}')}",
            *(f"<gray>{words} : <{GOLD}>{arg(f'r{first[g.id] + j}')}" for j, (words, _, _) in enumerate(kept[g.id])),
        ]

    # ------------------------------------------------------------------ the profile itself
    w = make("profil", "Ton profil")
    w.banner("profil", "Ton profil", "titre_lanterne", typed=arg("nom"))
    for key, art, words, at in (("pt", "medaille", "Parties", (0, 0, 4, 1)), ("vt", "coupe", "Victoires", (0, 5, 4, 1))):
        x, y, wide, high = w.panel(at)
        w.drawn(shared(art), x + 1, y, 14, high)
        w.text(words, x + 15, y + 4)
        w.number(arg(key), f"l{key}", x + wide - 3, y + 4, GOLD)
    facts = [
        f"<{GOLD}>{arg('ti')}",
        "",
        f"<gray>Parties : <white>{arg('pt')}",
        f"<gray>Victoires : <white>{arg('vt')}",
        f"<gray>Victoires de suite : <white>{arg('se')}",
        f"<gray>Succès : <white>{arg('su')} sur {len(ACHIEVEMENTS)}",
    ]
    w.cells([(0, 4)], "porte")
    w.place("joueur", (0, 4), {"playerHead": "%player%", "name": f"<{PINK}><b>%player%</b>", "lore": facts})
    for name, at in (("parties", (0, 0, 4, 1)), ("victoires", (0, 5, 4, 1))):
        w.place(name, at, tip(PINK, "ton profil", facts))
    # the title they wear, the game they play most
    titles = {0: FIRST, **{k: a[2] for k, a in enumerate(ACHIEVEMENTS, 1)}, parures.OWN: parures.TITLE}
    loved = {0: "Aucun encore", **{rank[g.id]: g.name for g in games}}
    for row, key, words, names, name, lines, value in (
        (1, "tt", "Ton titre", titles, "ton titre", [f"<{GOLD}>{arg('ti')}", "", "<gray>Il est écrit sous ton nom", "", "<green>Clique pour en choisir un"], SUCCESS),
        (2, "jf", "Le plus joué", loved, "ton jeu le plus joué", [f"<gray>Parties : <white>{arg('jn')}"], None),
    ):
        x, y, wide, _ = w.panel((row, 0, 9, 1))
        w.text(words, x + 6, y + 4, MAUVE)
        room = wide - 18 - w.font.wide(words)
        part = lambda text: w.part(x, lambda s: s.text(text, x + wide - 6 - w.fits(text, room), y + 4))
        w.choice(f"h.profil.{key}.@{key}", x, {n: part(text) for n, text in names.items()}, GOLD if row == 1 else SNOW)
        w.place("titre" if row == 1 else "prefere", (row, 0, 9, 1), tip(PINK, name, lines), order(value) if value else None, sign="name_tag" if row == 1 else "book")
    # one door for each family, as in the compass
    firsts = {family: value for value, family, page, _, _ in stats(games) if page == 1}
    doors = [(family, f"onglet_{family}", *FAMILIES[family][::2], value) for family, value in firsts.items()]
    doors.append(("tous", "pagode", "Tous", PINK, PAGE + 1))
    assert len(doors) <= 6, "the window of the profile has room for six families"
    x, y, *_ = w.rect((3, 0))
    w.text("Mes jeux", x + 2, y + 4, alphabet="titre")
    for k, (key, art, name, colour, value) in enumerate(doors, 9 - len(doors)):
        x, y, *_ = w.rect((3, k))
        picture, draw = shared(art)
        w.put(f"{picture}_porte", lambda: pieces.door(draw()), x, y)
        lines = ["<gray>Tes parties, tes victoires, tes records", "", "<green>Clique pour ouvrir"]
        w.place(key, (3, k), tip(colour, name, lines), order(value))
    lines = [f"<gray>Tu en as <white>{arg('su')} <gray>sur {len(ACHIEVEMENTS)}", "<gray>Chacun donne un titre", "", "<green>Clique pour ouvrir"]
    w.pink("succes", (4, 0, 4, 1), "coupe", "Succès", tip(GOLD, "succès", lines), order(SUCCESS), lift=4)
    x, y, wide, high = w.rect((4, 0, 4, 1))
    count, long = len(ACHIEVEMENTS), 46  # the same progress as in their window
    thin = {lit: w.font.picture(f"fil_de_jauge_{lit}", lambda lit=lit: pieces.thread(lit), y + high - 5)[0] + w.font.move(-1) for lit in (0, 1)}
    filled = lambda n: round(long * n / count) if n in (0, count) else min(long - 1, max(1, round(long * n / count)))
    w.choice(f"h.fil{count}.@su", x + (wide - long) // 2, {n: (thin[1] * filled(n) + thin[0] * (long - filled(n)), long) for n in range(count + 1)})
    lines = ["<gray>Traînées et effets de victoire", "", "<green>Clique pour ouvrir"]
    w.pink("recompenses", (4, 4, 5, 1), "cadeau", "Récompenses", tip(PINK, "récompenses", lines), order(REWARDS))
    w.foot(catalogue_pages.back(), catalogue_pages.home())
    out["profil"] = w.content()

    # ------------------------------------------------------------------ the games of a family, with their numbers
    def turns(page, count, value):
        """The arrows; value(page): what asks for it."""
        turn = lambda to: (tip("#ffd9ea", f"page {to}", [f"<gray>{page} sur {count}"]), order(value(to))) if 1 <= to <= count else None
        return (turn(page - 1), turn(page + 1)) if count > 1 else None

    for value, family, page, count, some in stats(games):
        name = FAMILIES[family][0]
        w = make(named(f"profil_{family}", page), f"Ton profil : {name}")
        w.banner("profil", "Ton profil", "titre_lanterne", name)
        for row, g in enumerate(some):
            k, at = rank[g.id], (row, 0, 9, 1)
            x, y, wide, high = w.panel(at)
            w.text(catalogue_pages.name_on_card(w.font, g.sheet), x + 20, y + 4, SNOW)
            for key, art, start in (("p", "medaille", 86), ("v", "coupe", 124)):
                w.drawn(shared(art), x + start, y, 12, high)
                w.number(arg(f"{key}{k}"), f"l{key}{k}", x + start + 33, y + 4, GOLD)
            w.place(g.id, (row, 0), {"material": g.icon.upper(), "name": tip(g.hexa, g.name)["name"], "flags": FLAGS, "lore": about(g), "model-id": pieces.MARK})
            w.place(g.id, (row, 1, 8, 1), tip(g.hexa, g.name, about(g)), state="nom")
        if len(some) < 5:  # a garden in what is left
            x, y, wide, high = w.rect((len(some), 0, 9, 5 - len(some)))
            w.drawn(shared("fleurs"), x, y, wide, high)
        w.foot(to_profile(), catalogue_pages.home(), turns=turns(page, count, lambda to: value - page + to), page=f"{page}/{count}")
        out[named(f"profil_{family}", page)] = w.content()

    # ------------------------------------------------------------------ all of them at once
    cut = pages(games)
    for page, some in enumerate(cut, 1):
        name = named("profil_tous", page)
        w = make(name, "Ton profil : tous les jeux", 5)
        w.banner("profil", "Ton profil", "titre_lanterne", "Tous les jeux")
        w.heading(0, "Survole un jeu", f"{len(games)} jeux")
        w.cells(GAMES_AT)
        for g, at in zip(some, GAMES_AT):
            w.place(g.id, at, {"material": g.icon.upper(), "name": tip(g.hexa, g.name)["name"], "flags": FLAGS, "lore": about(g)})
        w.foot(to_profile(), catalogue_pages.home(), turns=turns(page, len(cut), lambda to: PAGE + to), page=f"{page}/{len(cut)}")
        out[name] = w.content()

    # ------------------------------------------------------------------ the achievements: locked, unlocked, worn
    count, sheets, whole = len(ACHIEVEMENTS), success_pages(), views()

    def opened(name, sub):
        """A window of theirs, with how many one has."""
        w = make(name, "Tes succès")
        font = w.font
        w.banner(banner_of("succes", "profil"), "Tes succès", "titre_coupe", sub)
        x, y, wide, high = w.panel((0, 0, 9, 1))
        done = {n: w.part(x, lambda s: s.text(f"{n} / {count}", x + wide - 6 - font.wide(f"{n} / {count}"), y + 4)) for n in range(count + 1)}
        w.choice(f"h.sur{count}.@su", x, done, GOLD)
        step = (wide - 50) // count
        piece = lambda lit: font.picture(f"jauge_{step}_{int(lit)}", lambda: pieces.segment(step, lit), y + 5)[0]  # « step » wide
        w.choice(f"h.jauge{count}.@su", x + 6, {n: (font.move(-1).join([piece(True)] * n + [piece(False)] * (count - n)), count * step + 1) for n in range(count + 1)})
        return w, font

    def about_it(k, key, title, what):
        """What the mouse reads on one, before what a click does; and how far one is."""
        lines = [
            *("<gray>" + line for line in lore(what)),
            "",
            f"<gray>Titre : <white>{title}",
            *(f"<gray>Traînée : <white>{w_}" for _, w_, _, by in TRAILS if by == key),
            *(f"<gray>Effet de victoire : <white>{w_}" for _, w_, _, by in EFFECTS if by == key),
            "",
        ]
        return lines, [f"<gray>Tu en es à <white>{arg(f'a{k}')} <gray>sur {FAR[key][1]}"] if key in FAR else []

    for page, some in enumerate(whole, 1):
        name = named("profil_vue", page)
        w, font = opened(name, "Clique pour voir")
        x, y, *_ = w.rect((1, 0))
        w.put("rail_succes", lambda: pieces.rail(4 * SLOT - 4), x + 18, y + 1)
        for kept, (key, art, words, what) in enumerate(KEPT):
            x, y, *_ = w.rect((1 + kept, 0))
            picture, draw = shared(art)
            w.put(f"{picture}_la", lambda: pieces.tab(draw(), False), x, y)
            on = font.picture(f"{picture}_ici", lambda: pieces.tab(draw(), True), y - 2)
            w.choice(f"h.garde{kept}.@fi", x - 2, {kept: on})
            w.place(f"onglet_{key}", (1 + kept, 0), tip(PINK, words, [f"<gray>{what}", "", "<green>Clique pour afficher"]), order(view(page, kept)), sign=("book", "lime_dye", "gray_dye")[kept])
        for (k, (key, words, title, what, _)), at in zip(some, ALL_AT):
            x, y = 7 + SLOT * at[1], 17 + SLOT * at[0]

            def state(n):
                def draw():
                    im, art = pieces.cell(("ferme", "libre", "porte")[n]), picture_of(key)
                    im.alpha_composite(art if n else pieces.pale(art), (4, 4))
                    if n != 1:
                        mark = pieces.image(f"icones/{'coche' if n else 'cadenas'}")
                        im.alpha_composite(mark, (35 - mark.width, 35 - mark.height))
                    return im

                return font.picture(f"succes_{key}_{n}", draw, y)

            empty = font.picture("case_calme", lambda: pieces.cell("calme"), y)
            w.choice(f"h.vue.{k}.@s{k}", x, {**{n: state(n) for n in range(3)}, 3: empty})
            lines, far = about_it(k, key, title, what)
            wear = "<green>Maj + clic gauche : "
            for n, last in enumerate(([*far, f"<{PINK}>À débloquer"], ["<#8fe08f>Débloqué"], ["<#ffd65c>Tu portes ce titre"])):
                details = order(SUCCESS_PAGE + 1 + (k - 1) // len(sheets[0]))
                hints = ["", "<green>Clic gauche : voir les détails", *([wear + "porter son titre"] if n == 1 else [])]
                act = catalogue_pages.gestures(play=order(TITLE + k) if n == 1 else None, show=details)
                w.place(key, at, pieces.unseen(f"<{GOLD if n else 'gray'}><b>{words}</b>", [*lines, *last, *hints]), act, when=[says(f"s{k}", n)], state=n, sign=pieces.WEARS[n])
        w.foot(to_profile(), catalogue_pages.home(), turns=turns(page, len(whole), view), page=f"{page}/{len(whole)}")
        out[name] = w.content()

    for page, some in enumerate(sheets, 1):
        name = named("profil_succes", page)
        w, font = opened(name, "Un titre pour chacun")
        for row, (k, (key, words, title, what, icon)) in enumerate(some, 1):
            at = (row, 0, 9, 1)
            x, y, wide, high = w.rect(at)
            w.looks(at, f"s{k}", {0: "bas", 1: "calme", 2: "attend"})
            right = x + wide - 6
            lock, mark = font.picture("i_cadenas", lambda: pieces.image("icones/cadenas"), y + 5), font.picture("i_coche", lambda: pieces.image("icones/coche"), y + 5)
            small = font.picture(f"succes_{key}", lambda: picture_of(key, 24), y + 2)
            w.choice(f"h.marque{k}.@s{k}", x + 3, {0: (font.move(2) + lock[0], lock[1] + 2), 1: small, 2: small})
            w.choice(f"h.fait{row}.@s{k}", right - 6, {1: mark, 2: mark})
            put = lambda text: w.part(x, lambda s: s.text(text, x + 20, y + 4))
            w.choice(f"h.succes_non.{k}.@s{k}", x, {0: put(words)}, MAUVE)
            w.choice(f"h.succes_oui.{k}.@s{k}", x, {1: put(words), 2: put(words)}, SNOW)
            ends = lambda text, at: w.part(x, lambda s: s.text(text, at - font.wide(text), y + 4))
            room = wide - 20 - 6 - font.wide(words)
            if key in FAR:  # how far one is, until it is unlocked
                most = FAR[key][1]
                w.choice(f"h.avance{k}.@s{k}.@a{k}", x, {(0, n): ends(f"{n}/{most}", right) for n in range(most + 1)}, GOLD)
            else:
                w.choice(f"h.loin.{k}.@s{k}", x, {0: ends("À débloquer", right)} if room >= 52 else {0: ends("...", right)}, MAUVE)
            if room >= 46:
                w.choice(f"h.gagne.{k}.@s{k}", x, {1: ends("Débloqué", right - 9)}, GREEN)
            if room >= 36:
                w.choice(f"h.porte.{k}.@s{k}", x, {2: ends("Porté", right - 9)}, GOLD)
            lines, far = about_it(k, key, title, what)
            for state, last in enumerate(([*far, f"<{PINK}>À débloquer"], ["<#8fe08f>Débloqué", "<green>Clique pour porter son titre"], ["<#ffd65c>Tu portes ce titre", "<green>Clique pour l'enlever"])):
                shown, when = f"<{GOLD if state else 'gray'}><b>{words}</b>", [says(f"s{k}", state)]
                w.place(key, at, pieces.unseen(shown, [*lines, *last]), order(TITLE + k), when=when, state=state, sign=pieces.WEARS[state])
        there = catalogue_pages.back("Tous tes succès", order(view(1 + (some[0][0] - 1) // len(ALL_AT))))
        w.foot(there, catalogue_pages.home(), turns=turns(page, len(sheets), lambda to: SUCCESS_PAGE + to), page=f"{page}/{len(sheets)}")
        out[name] = w.content()

    # ------------------------------------------------------------------ the rewards: locked, ready, worn
    def reward(w, key, k, name, words, lines, act, at, art=None):
        """art: how it is drawn, for what is never locked: what the owner of the server has."""
        x, y = 7 + SLOT * at[1], 17 + SLOT * at[0]
        file = pieces.IMAGES / f"recompenses/{name}.png"
        free, art = bool(art), art() if art else pieces.image(file) if file.exists() else pieces.relief("fleur")
        marks = {0: "cadenas", 1: "libre", 2: "coche"}

        def state(n):
            def draw():
                im = pieces.cell(("ferme", "libre", "porte")[n])
                inside = pieces.pale(art) if n == 0 else art
                im.alpha_composite(inside, ((36 - inside.width) // 2, (36 - inside.height) // 2))
                mark = pieces.relief("fleur", 1).resize((11, 11), 0) if n == 1 else pieces.image(f"icones/{marks[n]}")
                im.alpha_composite(mark, (35 - mark.width, 35 - mark.height))
                return im

            return w.font.picture(f"recompense_{name}_{n}", draw, y)

        shown = range(1, 3) if free else range(3)
        w.choice(f"h.recompense.{name}.@{key}{k}", x, {n: state(n) for n in shown})
        told = (f"<{PINK}>À débloquer", "<green>Clique pour le mettre", "<#ffd65c>En service, clique pour l'enlever")
        for n in shown:
            w.place(f"{key}{k}", at, pieces.unseen(f"<{GOLD if n else 'gray'}><b>{words}</b>", [*lines, "", told[n]]), act, when=[says(f"{key}{k}", n)], state=n, sign=pieces.WEARS[n])

    for file, own in (("profil_recompenses", False), ("profil_parures", True)):
        w = make(file, "Récompenses")
        font = w.font
        w.banner("recompenses", "Récompenses", "titre_cadeau", "Gagnées par tes succès")
        for row, key, kind, title, all_of, places, base, extra in (
            (0, "t", "Traînée, dans le hub", "Traînées", TRAILS, TRAILS_AT, TRAIL, parures.TRAIL),
            (2, "v", "Quand tu gagnes une partie", "Effets", EFFECTS, EFFECTS_AT, EFFECT, parures.EFFECT),
        ):
            x, y, wide, _ = w.rect((row, 0, 9, 1))
            after = w.text(title, x + 2, y + 5, alphabet="titre")
            names = {0: "Aucune" if key == "t" else "Aucun"} | {k: one[1] for k, one in enumerate(all_of, 1)} | ({parures.OWN: extra} if own else {})
            # the thread stops where the name of what is worn starts
            part = lambda text: w.part(x, lambda s: s.text(text, x + wide - 2 - w.fits(text, wide - (after - x) - 8), y + 5))
            w.choice(f"h.porte_{key}{int(own)}.@{key}n", x, {n: part(text) for n, text in names.items()}, GOLD)
            for k, ((name, words, _, by), at) in enumerate(zip(all_of, places, strict=True), 1):
                lines = [f"<gray>{kind}", f"<gray>Succès : <white>{ACHIEVEMENTS[NUMBER[by] - 1][1]}"]
                reward(w, key, k, name, words, lines, order(base + k), at)
        x, y, wide, high = w.rect((4, 0, 9, 1))
        if own:
            w.text("Fondateur", x + 2, y + 5, alphabet="titre")
            for k, (at, words, kind, what, base) in enumerate(
                zip(
                    parures.PLACES,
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
            ):
                lines = [f"<gray>{kind}", *("<gray>" + line for line in lore(what)), "<gray>Réservé au fondateur"]
                reward(w, "f", k, f"fondateur_{k}", words, lines, order(base + parures.OWN), at, parures.ART[k - 1])
        else:  # what the marks mean
            w.panel((4, 0, 9, 1))
            marks = (("i_cadenas", lambda: pieces.image("icones/cadenas"), "À gagner"), ("marque_libre", lambda: pieces.relief("fleur", 1).resize((11, 11), 0), "Disponible"), ("i_coche", lambda: pieces.image("icones/coche"), "Porté"))
            left = x + (wide - sum(9 + font.wide(words) for *_, words in marks) - 2 * 9) // 2
            for name, draw, words in marks:
                w.drawn((name, draw), left, y, 6, high)
                left = w.text(words, left + 9, y + 4, MAUVE) + 8
        w.foot(to_profile(), catalogue_pages.home())
        out[file] = w.content()
    return out
