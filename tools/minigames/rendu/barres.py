"""Pills at the top of the screen (hud.py): line 1 says where you are, line 2 is live. No side board."""

from types import SimpleNamespace

from jeux.liste import ALL, GAMES
from lobby import fondateur, profil
from moteur import rejouer, veille
from moteur.arenes import (
    DUELS,
    FIGHTS,
    GATHER,
    MOST,
    NUMBER,
    OWN,
    RACES,
)
from moteur.commun import GR, NS, SNBT, ST, W
from moteur.regles import offer
from outils.regles.course import race_clock
from rendu import hud
from rendu.hud import pill, raw, row, seg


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
    pill(g["pill"][0], seg(g["name"], g["pill"][1])),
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
        g["id"]: offer(g, "pills")(
            SimpleNamespace(
                row=row,
                pill=pill,
                seg=seg,
                raw=raw,
                put=put,
                time=TIME,
                live=GAME_CLOCK,
                col=g["pill"][1],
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
        ic, col = g["pill"]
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
                    if g.get("resets") and k == 0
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
                g["alive"] + "]"
                if "alive" in g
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
            *(line for letter, score in g.get("counts", {}).items() for line in put(f"#{i}_{score}", letter)),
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
        if offer(g, "second_line"):
            kit = SimpleNamespace(left=left, digits=digits, time=time, live=live)
            playing = offer(g, "second_line")(g, kit)
        if g in DUELS:
            playing = [
                *site.duel_bar[i][1],
                (
                    f"execute if score #{i}_t mj_n matches ..4 run ",
                    row(many, pill("sablier", seg("Choix des équipes", GR))),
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
