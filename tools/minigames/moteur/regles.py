"""The games that have rules of their own: each module says what it does at each tick, each second and at the start."""

from types import SimpleNamespace

from jeux.banniere import regles as etendard
from jeux.bedwars import regles as bedwars
from jeux.block_party import regles as bal
from jeux.build_battle.regles import rules as build_rules
from jeux.de_a_coudre.regles import rules as dac_rules
from jeux.gun_game import regles as armes
from jeux.hanako.regles import rules as hanako_rules
from jeux.hide_seek.regles import rules as hide_rules
from jeux.hikabrain import regles as hikabrain
from jeux.imposteur import regles as imposteur
from jeux.kamikakushi.regles import rules as kami_rules
from jeux.loup_garou.regles import rules as loup_rules
from jeux.murder.regles import rules as murder_rules
from jeux.peinture import regles as peinture
from jeux.pictionary import regles as pictionary
from jeux.rush import regles as rush
from jeux.telephone import regles as telephone
from jeux.tours import regles as tours
from jeux.towers import regles as towers
from moteur.arenes import DUELS, GUN, LATE_JOIN, NUMBER, PHONE, PICTO
from moteur.atelier import FULL, commands
from moteur.commun import BED, DIM, NS, OUT, SC, SNBT, J, W, bar, leave
from moteur.pose import relative
from outils.regles import duels, metal, sculpture, toile

DUEL = {
    "hikabrain": hikabrain,
    "bedwars": bedwars,
    "rush": rush,
    "tours": tours,
    "towers": towers,
    "peinture": peinture,
    "banniere": etendard,
}  # teams that fight: their rules (duels.py), by game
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


def regles(site):
    """The rules of each game, then the canvases of those that draw."""
    arena_tick, charge, fn, own_sec, pack, tick = (
        site.arena_tick,
        site.charge,
        site.fn,
        site.own_sec,
        site.pack,
        site.tick,
    )
    for g in LATE_JOIN:
        lines = RULES_OF[g["game"]](
            g,
            SimpleNamespace(
                W=W,
                MAP=site.MAP,
                fn=fn,
                data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content)),
                structure=site.structure,
                NS=NS,
                SC=SC,
                SNBT=SNBT,
                FULL=FULL,
                bar=bar,
                leave=leave,
                number=NUMBER[g["id"]],
                map=site.blocks[g["id"]],
                commands=commands,
                relative=relative,
                exit=BED,
            ),
        )
        arena_tick[g["id"]] += lines["tick"]
        own_sec[g["id"]] = lines["second"]
        site.windows[g["id"]] = lines.get("windows")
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


def combats(site):
    """What the games with fights share, and the two checks that protect their maps."""
    charge, fn, pack, tick = site.charge, site.fn, site.pack, site.tick
    # What the duels share. Their maps never use a block that players place: they could be broken with it.
    drawn = {b.split("[")[0] for g in DUELS for b in site.blocks[g["id"]].values()}
    assert not drawn & set(duels.PLACED), sorted(drawn & set(duels.PLACED))
    tools = SimpleNamespace(
        W=W, fn=fn, data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content)), NS=NS, SNBT=SNBT
    )
    # the balls of fire of the Gun Game spare its map too; what players place elsewhere must still break
    spared = {b.split("[")[0] for g in GUN for b in site.blocks[g["id"]].values()}
    assert not spared & set(duels.PLACED), sorted(spared & set(duels.PLACED))
    lines = duels.shared(tools, drawn | spared)
    towers.shared(tools)
    metal.shared(tools)
    tick += ["# Duels", *lines["tick"]]
    site.duel_sec = [
        *lines["second"],
        f"execute in {DIM} as @e[type=item,distance=0..] if items entity @s contents {OUT} run kill @s",
    ]
    charge += lines["load"]
