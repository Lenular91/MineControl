"""The first picture, MINECONTROL on a rope of lanterns above the river, and the last one, at dawn.

These pictures have a height but no proportions: they keep their size in pixels at
any width, and the style sheet inside them moves the lanterns on a phone.
"""

from art import INK, PAPER, RIM, Art, branch, canopy
from lantern import halo, lantern, letter
from lettering import Lettering
from river import DAWN, NIGHT, H, W, river
from texts import FAREWELL, TAGLINE

NAME = "MINECONTROL"
HEIGHT = H * 2
LAST = 236

# Where a petal starts (from the middle), its head start in seconds, its color. They all move at the
# same instants, ten times a second, and stop after three falls: the page then costs nothing to show.
PETALS = [
    (-330, 1, "ffd9e6"), (-210, 9, "ffb9d1"), (-120, 5, "ffd9e6"), (-20, 12, "f897ba"), (70, 3, "ffd9e6"),
    (150, 8, "ffb9d1"), (240, 13, "ffd9e6"), (330, 6, "f897ba"), (410, 11, "ffd9e6"), (470, 2, "ffb9d1"),
]  # fmt: skip
FALL = 15


def _rope(count: int, pitch: int, top: int, sag: int) -> tuple[list[tuple[int, int]], str]:
    """Where the lanterns hang (x from the middle, y), and the curve that holds them."""
    middle = (count - 1) / 2
    end = (middle + 1.6) * pitch
    places = [round((k - middle) * pitch) for k in range(count)]
    curve = f"M{-end:g} {top}Q0 {top + 2 * sag} {end:g} {top}"
    return [(x, round(top + sag * (1 - (x / end) ** 2))) for x in places], curve


def _twig() -> Art:
    """Blossom at the edge of the phone version, where the trees do not fit."""
    art = Art(52, 40)
    branch(art, [(-2, 8), (14, 10), (28, 15), (42, 16)], 2.0, 0.5, young=False)
    branch(art, [(12, 10), (20, 20), (24, 28)], 1.2, 0.5, young=False)
    for x, y, rx, ry, count in [
        (6, 9, 10, 7, 14),
        (20, 12, 8, 5, 9),
        (24, 29, 7, 4, 7),
        (36, 16, 7, 4, 7),
        (8, 24, 7, 4, 6),
    ]:
        canopy(art, x, y, rx, ry, 80 + x, count, NIGHT.front, (0.6, -0.4), size=(2.8, 4.8))
    return art


def _image(art: Art, x: int, y: int, attributes: str = 'class="s"') -> str:
    return (
        f'<image {attributes} x="{x}" y="{y}" width="{art.w * 2}" height="{art.h * 2}" href="{art.uri()}"/>'
    )


def _frame(height: int, label: str, css: str, defs: str, middle: str, sides: str = "") -> str:
    """Rounded corners, and a drawing centered at any width."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="{height}" role="img" aria-label="{label}">'
        f"<style>.s{{image-rendering:pixelated}}{css}</style>"
        f'<defs><clipPath id="round"><rect width="100%" height="{height}" rx="16"/></clipPath>{defs}</defs>'
        f'<g clip-path="url(#round)"><svg x="50%" width="1" height="1" style="overflow:visible">{middle}</svg>{sides}'
        f'<rect x="1" y="1" width="100%" height="{height - 2}" rx="15" style="width:calc(100% - 2px)" '
        f'fill="none" stroke="#{RIM}" stroke-opacity=".55" stroke-width="2"/></g></svg>\n'
    )


def banner(lang: str) -> str:
    one, one_rope = _rope(11, 73, 8, 24)
    first, first_rope = _rope(4, 73, 4, 14)
    second, second_rope = _rope(7, 73, 112, 16)

    def places(points: list[tuple[int, int]]) -> str:
        return "".join(f".l{k}{{transform:translate({x}px,{y}px)}}" for k, (x, y) in enumerate(points))

    css = (
        ".two,.n{display:none}"
        "@keyframes on{0%{opacity:0}18%{opacity:.75}30%{opacity:.25}55%,100%{opacity:1}}"
        "@keyframes fall{from{transform:translate(0,-30px)}to{transform:translate(-150px,430px)}}"
        f".on{{animation:on .7s ease-out backwards}}.p{{animation:fall {FALL}s steps({FALL * 10}) 3 both}}"
        + places(one)
        + "".join(f".l{k} .on{{animation-delay:{0.5 + k * 0.17:.2f}s}}" for k in range(len(NAME)))
        + "@media(max-width:829px){.r{transform:scale(.7)}}"
        "@media(max-width:574px){.r{transform:scale(.8)}.one,.w{display:none}.two,.n{display:inline}"
        + places(first + second)
        + "}@media(max-width:429px){.r{transform:scale(.6)}}@media(max-width:314px){.r{transform:scale(.54)}}"
        "@media(prefers-reduced-motion:reduce){.on,.p{animation:none}.p{display:none}}"
    )
    off, on = (lantern(lit, half=17, tall=35, rim=10, cap=4, tassel=True) for lit in (False, True))
    lanterns = "".join(
        f'<g class="l{k}"><use href="#off"/><g class="on"><circle cy="50" r="74" fill="url(#halo)"/><use href="#lit"/></g>'
        f'<path d="{letter(sign, 6, 0, 49)}" fill="#{INK}"/></g>'
        for k, sign in enumerate(NAME)
    )
    petals = "".join(
        f'<path class="p" style="animation-delay:-{ahead}s" d="M{x} 0h6v2h-2v2h-4z" fill="#{color}"/>'
        for x, ahead, color in PETALS
    )
    letters = Lettering()
    wide, narrow = TAGLINE[lang]
    text = '<g class="w">' + "".join(
        letters.line(row, 0, 349 + k * 29, 21, anchor="middle", room=540) for k, row in enumerate(wide)
    )
    text += '</g><g class="n">' + "".join(
        letters.line(row, 0, 331 + k * 25, 18, anchor="middle", room=280) for k, row in enumerate(narrow)
    )
    twig = _twig()
    defs = (
        halo()
        + '<linearGradient id="deep" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f0920" stop-opacity="0"/>'
        '<stop offset=".45" stop-color="#0f0920" stop-opacity=".62"/><stop offset="1" stop-color="#0f0920" stop-opacity=".85"/></linearGradient>'
        + _image(off, -off.w, 0, 'id="off" class="s"')
        + _image(on, -on.w, 0, 'id="lit" class="s"')
        + letters.defs()
    )
    middle = (
        _image(river(NIGHT), -W, 0)
        + f'<rect x="{-W}" y="284" width="{W * 2}" height="{HEIGHT - 284}" fill="url(#deep)"/>'
        + f'<g class="r"><g fill="none" stroke="#8a6699" stroke-width="2"><path class="one" d="{one_rope}"/>'
        + f'<path class="two" d="{first_rope}{second_rope}"/></g>{lanterns}</g>{petals}<g fill="#{PAPER}">{text}</g></g>'
    )
    sides = (
        '<g class="n">'
        + _image(twig, 0, 150)
        + '<svg x="100%" width="1" height="1" style="overflow:visible">'
    )
    sides += _image(twig.flipped(), -twig.w * 2, 164) + "</svg></g>"
    return _frame(HEIGHT, f"MineControl. {' '.join(wide)}", css, defs, middle, sides)


def farewell(lang: str) -> str:
    letters = Lettering()
    rows = FAREWELL[lang]
    text = letters.line(" ".join(rows), 0, LAST - 26, 23, anchor="middle")
    small = "".join(
        letters.line(row, 0, LAST - 43 + 25 * k, 20, anchor="middle", room=294) for k, row in enumerate(rows)
    )
    css = ".n{display:none}@media(max-width:500px){.w{display:none}.n{display:inline}}"
    defs = (
        '<linearGradient id="mist" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe6e4" stop-opacity="0"/>'
        '<stop offset=".6" stop-color="#ffe6e4" stop-opacity=".88"/><stop offset="1" stop-color="#ffe6e4"/></linearGradient>'
    )
    middle = (
        _image(river(DAWN), -W, -112)
        + f'<rect x="{-W}" y="{LAST - 88}" width="{W * 2}" height="88" fill="url(#mist)"/>'
        + f'<g fill="#{INK}"><g class="w">{text}</g><g class="n">{small}</g></g>'
    )
    return _frame(LAST, " ".join(rows), css, defs + letters.defs(), middle)
