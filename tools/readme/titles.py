"""Section titles: a lit lantern with its sign, on a rope that runs across the page at any width."""

from art import INK, RIM, Art, branch, canopy
from lantern import halo, lantern
from lettering import Lettering, width
from texts import TITLES

ABOVE = 24  # air above the rope, after a picture
HEIGHT = 84 + ABOVE
SIZE = 32
PHONE = 27
PINK = "e0568f"  # readable on GitHub's white and dark pages


def _twig(seed: int) -> Art:
    """The end of a cherry branch, coming from the right. Never twice the same."""
    art = Art(86, 40)
    branch(art, [(88, 4), (66, 9), (44, 11), (20, 17), (6, 15)], 2.0, 0.5, -1)
    branch(art, [(58, 10), (46, 18), (38, 25)], 1.0, 0.5, -1)
    branch(art, [(34, 13), (26, 8), (16, 5)], 0.8, 0.5, -1)
    clusters = [(74, 8, 12, 6, 14), (57, 11, 9, 5, 9), (39, 25, 7, 4, 6), (33, 11, 6, 4, 5)]
    for x, y, rx, ry, count in [*clusters, (15, 6, 6, 3, 5), (7, 16, 5, 3, 4), (48, 18, 4, 3, 3)]:
        canopy(art, x, y, rx, ry, seed + x, count, toward=(-0.5, 0.6), size=(2.6, 4.6))
    for k in range(5):
        x, y = 8 + (seed * 7 + k * 17) % 60, 26 + (seed * 3 + k * 5) % 13
        art.rect(x, y, x + 1, y, "ffb9d1" if k % 2 else "f897ba")
    return art


def title(name: str, lang: str) -> str:
    seed, (_, sign, texts) = next((k, t) for k, t in enumerate(TITLES) if t[0] == name)
    parts = texts[lang].split("|")
    text = " ".join(parts)
    letters = Lettering()
    lamp, twig = lantern(True, half=13, tall=27, rim=8, cap=3), _twig(11 + seed)
    left = 40 - lamp.w
    mark, wide = letters.line(sign, 40, 56, 29, anchor="middle"), letters.line(text, 84, 54, SIZE)
    # on a phone, one size for every title: the long ones take two lines
    rows = [text] if width(text, PHONE) <= 294 - 84 else parts
    narrow = "".join(
        letters.line(row, 84, (53 if len(rows) == 1 else 41) + 29 * k, PHONE, room=294 - 84)
        for k, row in enumerate(rows)
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="{HEIGHT}" role="img" aria-label="{text}">'
        "<style>.s{image-rendering:pixelated}.n{display:none}@media(max-width:520px){.end{display:none}}"
        "@media(max-width:430px){.w{display:none}.n{display:inline}}</style>"
        f"<defs>{halo()}{letters.defs()}</defs>"
        f'<g transform="translate(0 {ABOVE})">'
        '<svg width="100%" height="30" viewBox="0 0 100 30" preserveAspectRatio="none">'
        f'<path d="M0 4Q40 18 100 6" fill="none" stroke="#{RIM}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>'
        '<circle cx="40" cy="44" r="40" fill="url(#halo)"/>'
        f'<image class="s" x="{left}" y="8" width="{lamp.w * 2}" height="{lamp.h * 2}" href="{lamp.uri()}"/>'
        f'<g fill="#{INK}">{mark}</g><g fill="#{PINK}"><g class="w">{wide}</g><g class="n">{narrow}</g></g>'
        '<svg x="100%" width="1" height="1" style="overflow:visible">'
        f'<image class="s end" x="{-twig.w * 2}" width="{twig.w * 2}" height="{twig.h * 2}" href="{twig.uri()}"/></svg></g></svg>\n'
    )
