"""Pills at the top of the screen (hud.py): line 1 says where you are, line 2 is live. No side board."""

from types import SimpleNamespace

from jeux.block_party import regles as bal
from jeux.build_battle.regles import when as build_when
from jeux.de_a_coudre.regles import when as dac_when
from jeux.gun_game import regles as armes
from jeux.hanako.regles import when as hanako_when
from jeux.hide_seek.regles import mark as hide_mark
from jeux.hide_seek.regles import when as hide_when
from jeux.imposteur import annonces
from jeux.imposteur import regles as imposteur
from jeux.kamikakushi.regles import when as kami_when
from jeux.liste import ALL, GAMES
from jeux.loup_garou.regles import SIX as LOUP_PLAYERS
from jeux.loup_garou.regles import when as loup_when
from jeux.murder.regles import when as murder_when
from jeux.pictionary import regles as pictionary
from jeux.telephone import regles as telephone
from lobby import fondateur, profil
from moteur import rejouer, veille
from moteur.arenes import (
    BASE_OF,
    BUILD,
    DAC,
    DUELS,
    FIGHTS,
    GATHER,
    GUN,
    HANAKO,
    HIDE,
    KAMI,
    LOUP,
    MOST,
    MURDER,
    NUMBER,
    OWN,
    PALACE,
    PARTY,
    PHONE,
    PICTO,
    RACES,
)
from moteur.commun import GR, NS, SNBT, ST, W
from moteur.regles import DUEL
from outils.regles.course import race_clock
from rendu import hud
from rendu.hud import pill, raw, row, seg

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


def put(score, to, table="n"):  # a score becomes ready-made digits
    return [
        f"execute store result storage {ST} a.i int 1 run scoreboard players get {score} mj_n",
        f'data modify storage {ST} a merge value {{vers:"{to}",table:"{table}"}}',
        f"function {NS}:hud/lit with storage {ST} a",
    ]


TIME = (raw("$(m)", "#ffd65c"), seg(":", "#ffd65c"), raw("$(s)", "#ffd65c"))
GAME_CLOCK = pill("horloge", *TIME)


def bed_pills(site, i, teams):
    """A pill for each team still in the game: its bed, broken or not, and how many players it has left."""
    fn = site.fn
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


# The rooms of the duels, and what a player asks for (salles.py)
NAMED = lambda g, *more: row(
    pill(NEED[BASE_OF(g)][0], seg(g["name"], NEED[BASE_OF(g)][1])),
    *more,
    pill("carte", seg(g["map"], "#8fe08f")),
)


def debut(site):
    """The digits, and what draws the map again when it changed."""
    charge, fn = site.charge, site.fn
    charge += [
        f"execute unless score #carte mj_n matches {site.MAP} run schedule function {NS}:construire 40t",
        f"execute if score #rate mj_n matches 1 run schedule function {NS}:construire 40t",
        f"execute if score #carte mj_n matches {site.MAP} unless score #revision mj_n matches {site.REVISION} run schedule function {NS}:deco 200t",
        f"scoreboard players set #revision mj_n {site.REVISION}",
    ]  # first start: draw the map; after an update: its signs and characters
    charge += [
        f"bossbar remove {NS}:{k}" for k in ("hub", *[g["id"] for g in GAMES])
    ]  # bars of the older versions
    charge += LOOK + ["scoreboard players set #60 mj_n 60"]
    W(
        fn / "hud/lit.mcfunction",
        f"$data modify storage {ST} t.$(vers) set from storage {ST} $(table)[$(i)]\n",
    )


def equipes(site):
    """The bars of the duels: a pill for each team."""
    charge = site.charge
    charge += newbar(f"{NS}:hub_1") + newbar(f"{NS}:hub_2")
    site.duel_bar = {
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
                teams=lambda i, teams: bed_pills(site, i, teams),
            ),
            g["id"],
        )
        for g in DUELS
    }


def barres(site):
    """What tells an arena from the others of its game: its bars, and the second that fills them."""
    arena_sec, charge, fn, own_sec = site.arena_sec, site.charge, site.fn, site.own_sec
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
                + (
                    rejouer.finished(NS, site.played[i])
                    if k == 3
                    else rejouer.left(site.played[i])
                    if k == 0
                    else ""
                )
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
                + (
                    f"function {NS}:{i}/{'depart' if k == 2 else 'pret'}\n"
                    if g in OWN and k in (1, 2)
                    else ""
                )
                + (
                    f"execute as @a[tag=mj_vivant_{i},tag=!mj_arrive,scores={{mj_etape=0..}}] at @s run function {NS}:{i}/perdu\n"
                    if g in RACES and k == 3
                    else ""
                )
                + (profil.feast(NS, site.played[i]) if k == 3 else ""),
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
            *(race_clock(site, i) if g in RACES else own_sec.get(i, ())),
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
            *(site.duel_bar[i][0] if g in DUELS else []),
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
                *(
                    (f"execute {c} run ", row(lives, pill("sablier", seg(name, GR), *time)))
                    for name, c in states
                ),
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
            found = pill(
                "fantome", raw("$(a)", "#ffd65c"), seg("/", GR), raw("$(b)", GR), seg(" talismans", GR)
            )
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
                *site.duel_bar[i][1],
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
                        pill(
                            "pinceau",
                            seg("Atelier libre ", "#ffd65c"),
                            raw(f"$({i})", "white"),
                            seg("/3", GR),
                        ),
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
