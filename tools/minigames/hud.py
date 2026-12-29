"""Top of the screen "pills": our own pixel font and icons, sent to players as a small resource pack.
Every glyph carries its own piece of dark background, so a pill always fits its text."""

import hashlib
import json
import zipfile
from pathlib import Path

RAW = """
A .###. #...# #...# ##### #...# #...# #...#
B ####. #...# #...# ####. #...# #...# ####.
C .#### #.... #.... #.... #.... #.... .####
D ####. #...# #...# #...# #...# #...# ####.
E ##### #.... #.... ####. #.... #.... #####
É ...#. ..#.. ##### #.... ####. #.... #####
F ##### #.... #.... ####. #.... #.... #....
G .#### #.... #.... #..## #...# #...# .####
H #...# #...# #...# ##### #...# #...# #...#
I ### .#. .#. .#. .#. .#. ###
J ..### ...#. ...#. ...#. ...#. #..#. .##..
K #...# #..#. #.#.. ##... #.#.. #..#. #...#
L #.... #.... #.... #.... #.... #.... #####
M #...# ##.## #.#.# #.#.# #...# #...# #...#
N #...# ##..# ##..# #.#.# #..## #..## #...#
O .###. #...# #...# #...# #...# #...# .###.
P ####. #...# #...# ####. #.... #.... #....
Q .###. #...# #...# #...# #.#.# #..#. .##.#
R ####. #...# #...# ####. #.#.. #..#. #...#
S .#### #.... #.... .###. ....# ....# ####.
T ##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..
U #...# #...# #...# #...# #...# #...# .###.
V #...# #...# #...# #...# .#.#. .#.#. ..#..
W #...# #...# #...# #.#.# #.#.# ##.## #...#
X #...# #...# .#.#. ..#.. .#.#. #...# #...#
Y #...# #...# .#.#. ..#.. ..#.. ..#.. ..#..
Z ##### ....# ...#. ..#.. .#... #.... #####
a ..... ..... .###. ....# .#### #...# .####
b #.... #.... ####. #...# #...# #...# ####.
c .... .... .### #... #... #... .###
d ....# ....# .#### #...# #...# #...# .####
e ..... ..... .###. #...# ##### #.... .####
f ..## .#.. #### .#.. .#.. .#.. .#..
g ..... ..... .#### #...# #...# #...# .#### ....# .###.
h #.... #.... ####. #...# #...# #...# #...#
i # . # # # # #
j ..# ... ..# ..# ..# ..# ..# #.# .#.
k #... #... #..# #.#. ##.. #.#. #..#
l #. #. #. #. #. #. .#
m ..... ..... ##.#. #.#.# #.#.# #.#.# #.#.#
n ..... ..... ####. #...# #...# #...# #...#
o ..... ..... .###. #...# #...# #...# .###.
p ..... ..... ####. #...# #...# #...# ####. #.... #....
q ..... ..... .#### #...# #...# #...# .#### ....# ....#
r .... .... #.## ##.. #... #... #...
s ..... ..... .#### #.... .###. ....# ####.
t .#.. .#.. #### .#.. .#.. .#.. ..##
u ..... ..... #...# #...# #...# #...# .####
v ..... ..... #...# #...# #...# .#.#. ..#..
w ..... ..... #...# #...# #.#.# #.#.# .#.#.
x ..... ..... #...# .#.#. ..#.. .#.#. #...#
y ..... ..... #...# #...# #...# #...# .#### ....# .###.
z ..... ..... ##### ...#. ..#.. .#... #####
é ...#. ..#.. .###. #...# ##### #.... .####
è .#... ..#.. .###. #...# ##### #.... .####
ê ..#.. .#.#. .###. #...# ##### #.... .####
â ..#.. .#.#. .###. ....# .#### #...# .####
à .#... ..#.. .###. ....# .#### #...# .####
î .#. #.# ... .#. .#. .#. .#.
ç .... .... .### #... #... #... .### .#.. ##..
ô ..#.. .#.#. .###. #...# #...# #...# .###.
0 .###. #...# #...# #...# #...# #...# .###.
1 .#. ##. .#. .#. .#. .#. ###
2 .###. #...# ....# ..##. .#... #.... #####
3 .###. #...# ....# ..##. ....# #...# .###.
4 ...#. ..##. .#.#. #..#. ##### ...#. ...#.
5 ##### #.... ####. ....# ....# #...# .###.
6 .###. #.... #.... ####. #...# #...# .###.
7 ##### ....# ...#. ...#. ..#.. ..#.. ..#..
8 .###. #...# #...# .###. #...# #...# .###.
9 .###. #...# #...# .#### ....# ....# .###.
% #...# #..#. ..#.. ..#.. ..#.. .#..# #...#
/ ....# ....# ...#. ..#.. .#... #.... #....
: . . # . . . #
' # # . . . . .
- .... .... .... #### .... .... ....
. . . . . . . #
! # # # # # . #
"""
GL = {}
for l in RAW.strip().splitlines():
    k, *r = l.split(" ")
    GL[k] = [x.replace(".", "0").replace("#", "1") for x in r]
PAL = {
    "r": (226, 60, 52),
    "R": (158, 30, 34),
    "w": (255, 255, 255),
    "l": (214, 219, 228),
    "g": (150, 158, 172),
    "k": (38, 38, 48),
    "p": (255, 158, 207),
    "P": (222, 104, 164),
    "y": (255, 214, 92),
    "o": (240, 150, 50),
    "c": (150, 226, 255),
    "b": (74, 160, 236),
    "n": (134, 92, 58),
    "v": (120, 214, 120),
    "V": (66, 158, 82),
    "B": (38, 96, 176),
    "O": (196, 146, 34),
    "C": (92, 190, 226),
    "e": (64, 214, 126),
    "E": (28, 150, 84),
}
ICONS = {
    "fleur": "...ppp... ..ppppp.. pp.pPp.pp ppppyPppp pPPyyyPPp .pppyppp. .pppPppp. .ppp.ppp. ..p...p..",
    "gens": "......... ..ll..... .llll.gg. .llll.ggg ..ll..gg. ......... .lllll.gg lllllllgg lllllllgg",
    "tnt": "....y.o.. ....ky... rrrrkrrrr rRrRrRrRr wwwwwwwww wkkwkwkkw wwkwkwkww wwwwwwwww rRrRrRrRr",
    "neige": "....c.... .c.ccc.c. ..c.c.c.. .c.ccc.c. ccccwcccc .c.ccc.c. ..c.c.c.. .c.ccc.c. ....c....",
    "carte": "vv......v vvvv.vvvv vVvvvvVvv vVvvbbVvv vvvbbbvvv vvVbbvvrv vvVvvvrvr .vVvvvvrv ....vv...",
    "coeur": "......... .rr...rr. rwrr.rrrr rwrrrrrrr rrrrrrrrr .rrrrrRR. ..rrrRR.. ...rRR... ....R....",
    "horloge": "..yyyyy.. .ywwwwwy. ywwwkwwwy ywwwkwwwy ywwwkkkwy ywwwwwwwy ywwwwwwwy .ywwwwwy. ..yyyyy..",
    "sablier": "nnnnnnnnn .l.....l. .lyyyyyl. ..lyyyl.. ...lyl... ..l.y.l.. .l..y..l. .lyyyyyl. nnnnnnnnn",
    "torii": "rrrrrrrrr RRRRRRRRR ..r...r.. .rrrrrrr. ..R...R.. ..r...r.. ..r...r.. ..r...r.. .kk...kk.",
    "banniere": "yy....... .nRRRRRR. .nRRwRRRR .nRwyRRR. .nRRwRR.. .nRRRRRR. .n....... .n....... nnn......",
    "pinceau": ".......nn ......nnn .....nnn. ....nnn.. ...gnn... ..ppg.... .pppp.... .ppp..... pp.......",
    "dague": ".......lw ......lwl .....lwl. ....lwl.. .y.lwl... .yywl.... ..yy..... .nnyy.... nn.......",
    "coupe": ".yyyyyyy. yyywyyoyy y.ywyyo.y .yywyyoy. ...yyo... ....y.... ....y.... ..yyyyo.. ..nnnnn..",
    "loupe": "..llll... .lccccl.. lcwwcccl. lcwccccl. lccccccl. lccccccl. .lccccl.. ..llllnn. .......nn",
    "loup": "g.......g gg.....gg gPg...gPg ggggggggg gyygggyyg ggggggggg .llgkgll. ..lkkkl.. ...lll...",
    "puits": "...RRR... .RRRRRRR. RRRRRRRRR .n.....n. .n.....n. ggggggggg glcccccgl glcbbbcgl .ggggggg.",
    "goutte": "....b.... ...bbb... ...bcb... ..bbcbb.. .bbcbbbb. .bbcbbbb. .bbbbbbb. ..bbbbb.. .........",
    "oeil": "......... ..wwwww.. .wwPPPww. wwPPkPPww wwPkkkPww wwPPkPPww .wwPPPww. ..wwwww.. .........",
    "lit": "......... ......... ww....... wwrrrrrr. wwrrrrrrr RRRRRRRRR nnnnnnnnn n.......n n.......n",
    "eclair": "....yyyy. ...yyyy.. ..yyyy... .yyyyyyy. ....yyyo. ...yyo... ..yyo.... .yyo..... .yo......",
    "donjon": "....y.... ..kkkkk.. ...www... .kkkkkkk. ..wwwww.. kkkkkkkkk .wwwRwww. .wwRRRww. ggggggggg",
    "pagode": "....y.... ...kkk... ..kkkkk.. ...rwr... .kkkkkkk. ..rwwwr.. kkkkkkkkk .rwcccwr. .rcCCCcr.",
    "pont": "......... .R.....R. .r.....r. yyyyyyyyy yoyoyoyoy .oo...oo. .o.....o. bbbcbbbcb .bbb.bbb.",
    "epees": "ll.....ll lcl...lcl .lcl.lcl. ..lclcl.. ...lcl... .y.l.l.y. ..y...y.. .n.y.y.n. nn.....nn",
    "lit_casse": "......... ....w.... ww.....w. wwg..g.gg wwgg...gg kkkk..kkk nnnn.nnnn n.......n n.......n",
    "diamant": "......... ..cwccc.. .cwwcccC. cwwcccCCc CcwcccCcC .CcccCcC. ..CccCC.. ...CCC... ....C....",
    "lingot": "......... ......... ...yyyyyo ..ywwyyoO .yyyyyyOO yyyyyyoOO yyyyyyOO. oooooOO.. .........",
    "emeraude": "...eee... ..eweee.. .ewweeeE. .eweeeeE. .eweeeeE. .eeeeeEE. .eeeeEEE. ..eeEEE.. ...EEE...",
    "pioche": "..cccc... .cwwwccc. ...CCnccc ....nn.cC ...nn..cC ..nn...cC .nn....C. nn....... n........",
    "jouer": ".v....... .vvv..... .vwvvv... .vwvvvvv. .vvvvvvvv .vvvvvVV. .vvvVV... .vVV..... .V.......",
    "boussole": "..ggggg.. .glllllg. gllllrrlg glllrRrlg gllwkRllg glwwwlllg glwwllllg .glllllg. ..ggggg..",
    "de": ".wwwwwww. wwwwwwwww wwkwwwkww wwwwwwwww wwwwkwwww wwwwwwwww wwkwwwkww lwwwwwwwl .lllllll.",
    "fantome": "..kkkkk.. .kkkkkkk. kkwwwwwkk kwkkwkkwk kwkrwkrwk kwwwwwwwk kkwkkkwkk kkwwkwwkk kk.www.kk",
    "sapin": "....k.... ...kkk... ..kkgkk.. ...kkk... ..krkrk.. .kkkgkkk. ..kkkkk.. .kkgkkkk. ....n....",
    "bateau": "....n.... ....npp.. ....nppp. ....npppp ....nppp. ....n.... nn..n..nn .nnnnnnn. ccwccwccw",
    "aile": "pp.....pp ppp...ppp pppp.pppp ppppppppp ppppppppp ppp.p.ppp pp..p..pp p...p...p .........",
    "eventail": "..ppppp.. .ppwpPpp. pPpppPpwp ppPwpPppp wppPpPppp .ppPnPpp. ..ppnpp.. ...nnn... ....r....",
    "musique": "..ppppppp ..ppppppp ..p.....p ..p.....p ..p.....p ..p...ppp pppp..ppp pppp..ppp .pp......",
    "palette": "..nnnnn.. .nnnnnnn. nnrrnbbnn nnrrnbbnn nnnnnnnnn nyynn...n nyynn..nn .nnnnnnn. ..nnnn...",
    "masque": "y.......y yy.....yy .rrrrrrr. rkrrrrrkr rykrrrkyr rrrrrrrrr .rwkkkwr. .RwkkkwR. ..RRRRR..",
    "combine": ".rrrrrrr. rrrrrrrrr rrr...rrr rr..k..rr ....k.... ..rrrrr.. .rrwwwrr. .rrwwwrr. rrrrrrrrr",
    "cloche": "....r.... ...yyy... ..ywyyo.. ..ywyyo.. ..ywyyo.. .yywyyyo. ooooooooo ...nnn... ....n....",
    "etoile": "....y.... ....y.... ...ywy... yyyywyyyy .yyyyyyo. ..yyyyo.. ..yyoyo.. .yyo..yo. .y.....o.",
}
# The bed of each team
for _name, _light, _dark in (
    ("rouge", "r", "R"),
    ("bleu", "b", "B"),
    ("vert", "v", "V"),
    ("jaune", "y", "O"),
):
    ICONS[f"lit_{_name}"] = ICONS["lit"].replace("r", _light).replace("R", _dark)
# The disguise of Hide and Seek: a fox mask, as at the festivals
MASK = """
.rr..........rr.
.rwr........rwr.
.rwwr......rwwr.
.rwpwr....rwpwr.
.rwppwrrrrwppwr.
.rwwwwwrrwwwwwr.
.rwrrwwrrwwrrwr.
.rwwwwwwwwwwwwr.
.rwkkkwwwwkkkwr.
.rwwkkkwwkkkwwr.
..rwwwwwwwwwwr..
..rrrwwwwwwrrr..
...rwrrwwrrwr...
....rwwkkwwr....
.....rwrrwr.....
......rrrr......
"""
# Its noises: a suzu, the round bell of the shrines
BELL = """
......rrr.......
.....r...r......
.....r...r......
......r.r.......
.......r........
.....yyyyy......
....ywwyyyo.....
...ywwyyyyyo....
...ywyyyyyyo....
...yyyyyyyyo....
...nnnnnnnnn....
...yyyyyyyyo....
...yyykkkyyo....
....yyykyyo.....
.....ooooo......
................
"""
NEG, GAP = "\uf801", "\uf802"
L, Rr, SP = "\ue000", "\ue001", "\ue002"
IC = {k: chr(0xE010 + i) for i, k in enumerate(ICONS)}
join = lambda s: "".join(SP + NEG if c == " " else c + NEG for c in s)


def seg(t, col="white"):
    assert all(c in GL or c == " " for c in t), t
    return {"text": join(t), "color": col}


raw = lambda macro, col: {"text": macro, "color": col}  # digits filled in by a macro: already joined


def pill(icon, *parts):
    return [
        {"text": L + NEG + IC[icon] + NEG + SP + NEG, "color": "white"},
        *parts,
        {"text": Rr, "color": "white"},
    ]


def row(*pills):
    o = []
    for i, p in enumerate(pills):
        o += ([{"text": GAP}] if i else []) + p
    return {"text": "", "font": "minijeux:pastille", "shadow_color": 0, "extra": o}


H, CW, TOP = 13, 12, 3
BG = (12, 12, 18, 150)


def cells():
    C = {L: ("cap", 4), Rr: ("cap2", 3), SP: ("vide", 3)}
    for k in GL:
        C[k] = ("lettre", len(GL[k][0]) + 1)
    for k in IC:
        C[IC[k]] = ("icone", 10)
    return C


def draw():
    from PIL import Image

    C = cells()
    ks = list(C)
    rows = [ks[i : i + 16] for i in range(0, len(ks), 16)]
    im = Image.new("RGBA", (16 * CW, len(rows) * H))
    for j, r in enumerate(rows):
        for i, k in enumerate(r):
            t, w = C[k]
            X, Y = i * CW, j * H
            put = lambda x, y, c: im.putpixel((X + x, Y + y), c)
            for x in range(w):
                for y in range(H):
                    if not (y in (0, H - 1) and ((t == "cap" and x == 0) or (t == "cap2" and x == w - 1))):
                        put(x, y, BG)
            if t == "lettre":
                g = GL[k]
                for col, d in (((58, 58, 62, 255), 1), ((255, 255, 255, 255), 0)):
                    for y, l in enumerate(g):
                        for x, c in enumerate(l):
                            if c == "1":
                                put(x + d, TOP + y + d, col)
            if t == "icone":
                n = [a for a in IC if IC[a] == k][0]
                for y, l in enumerate(ICONS[n].split(" ")):
                    assert len(l) == 9, (n, y, l)
                    for x, c in enumerate(l):
                        if c != ".":
                            put(x, 2 + y, PAL[c] + (255,))
    return im, ["".join(r + ["\0"] * (16 - len(r))) for r in rows]


def bed():
    """The game's own red bed, but not in the hands of the others: an invisible player still shows them."""
    half = lambda part, z: {
        "type": "minecraft:special",
        "base": "minecraft:item/red_bed",
        "model": {"type": "minecraft:bed", "part": part, "texture": "minecraft:red"},
        "transformation": {
            "left_rotation": [0.0, -0.70710677, 0.70710677, 0.0],
            "right_rotation": [0.0, 0.0, 0.0, 1.0],
            "scale": [1.0, 1.0, 1.0],
            "translation": [1.0, 0.5625, z],
        },
    }
    return {"type": "minecraft:composite", "models": [half("head", 1.0), half("foot", 0.0)]}


def secret(model):
    """An item only its owner sees."""
    hands = ["thirdperson_lefthand", "thirdperson_righthand"]
    return {
        "model": {
            "type": "minecraft:select",
            "property": "minecraft:display_context",
            "cases": [{"when": hands, "model": {"type": "minecraft:empty"}}],
            "fallback": model,
        }
    }


def night():
    """What a sleeping player sees: the whole screen, nothing of the game behind it."""
    from random import Random

    from PIL import Image, ImageDraw

    w, h = 320, 180
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(0, h, 6):  # flat bands, as in the other drawings
        t = y / h
        d.rectangle((0, y, w, y + 5), (int(9 + 26 * t), int(8 + 14 * t), int(26 + 32 * t), 255))
    r = Random(3)
    for _ in range(70):
        x, y, c = r.randrange(w), r.randrange(110), r.choice((90, 140, 200))
        im.putpixel((x, y), (c, c, min(255, c + 30), 255))
    d.ellipse((246, 18, 282, 54), (255, 236, 190, 255))
    d.ellipse((236, 12, 272, 48), (12, 10, 32, 255))
    dark = (6, 5, 16, 255)
    for x, wide, tall in (
        (-10, 74, 34),
        (58, 56, 26),
        (110, 66, 38),
        (172, 58, 28),
        (226, 70, 36),
        (288, 60, 26),
    ):
        top = h - tall
        for k in range(12):  # a roof with its corners turned up
            d.rectangle((x + 10 - k, top - 12 + k, x + wide - 10 + k, top - 12 + k), dark)
        d.rectangle((x - 3, top - 2, x, top), dark)
        d.rectangle((x + wide, top - 2, x + wide + 3, top), dark)
        d.rectangle((x + 8, top, x + wide - 8, h), dark)
        d.rectangle((x + wide // 2 - 3, h - 14, x + wide // 2 + 2, h - 9), (120, 78, 40, 255))
    return im


def build(out, more):
    """The pack; more: path -> picture or JSON, what the other modules draw."""
    import io

    from PIL import Image

    im, chars = draw()
    F = {}
    png = lambda i: (b := io.BytesIO(), i.save(b, "PNG", optimize=True), b.getvalue())[2]
    F["pack.mcmeta"] = json.dumps(
        {"pack": {"description": "Mini-jeux (MineControl)", "min_format": [84, 0], "max_format": [84, 99]}}
    ).encode()
    F["assets/minijeux/textures/font/pastille.png"] = png(im)
    F["assets/minijeux/font/pastille.json"] = json.dumps(
        {
            "providers": [
                {"type": "space", "advances": {NEG: -1, GAP: 4}},
                {
                    "type": "bitmap",
                    "file": "minijeux:font/pastille.png",
                    "height": H,
                    "ascent": 7,
                    "chars": chars,
                },
            ]
        }
    ).encode()
    for n in ("background", "progress"):
        F[f"assets/minecraft/textures/gui/sprites/boss_bar/white_{n}.png"] = png(
            Image.new("RGBA", (182, 5))
        )  # white bars carry the pills only
    F["assets/minijeux/textures/misc/nuit.png"] = png(night())
    models = {"items/lit": secret(bed()), "items/nuit": {"model": {"type": "minecraft:empty"}}}
    for name, art in (("masque", MASK), ("clochette", BELL)):
        im = Image.new("RGBA", (16, 16))
        for y, line in enumerate(art.split()):
            for x, c in enumerate(line):
                if c != ".":
                    im.putpixel((x, y), PAL[c] + (255,))
        F[f"assets/minijeux/textures/item/{name}.png"] = png(im)
        models[f"models/item/{name}"] = {
            "parent": "minecraft:item/generated",
            "textures": {"layer0": f"minijeux:item/{name}"},
        }
        models[f"items/{name}"] = secret({"type": "minecraft:model", "model": f"minijeux:item/{name}"})
    for path, content in models.items():
        F[f"assets/minijeux/{path}.json"] = json.dumps(content).encode()
    for path, content in more.items():
        F[path] = (
            content
            if isinstance(content, bytes)
            else json.dumps(content).encode()
            if isinstance(content, dict)
            else png(content)
        )
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for k in sorted(F):
            z.writestr(zipfile.ZipInfo(k, (2026, 1, 1, 0, 0, 0)), F[k], zipfile.ZIP_DEFLATED, 9)
    return hashlib.sha1(Path(out).read_bytes()).hexdigest()
