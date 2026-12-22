"""The two buttons under the banner: download, and read in the other language."""

from art import INK
from lettering import Lettering, width
from texts import BUTTONS

HEIGHT = 58


def button(name: str, lang: str) -> str:
    text = BUTTONS[name][lang]
    main = name == "download"
    size, left = 21 if main else 18, 58 if main else 26
    wide = round(left + width(text, size) + 26)
    letters = Lettering()
    line = letters.line(text, left, 36 if main else 35, size)
    arrow = "M31 16h4v14h6v2h-2v2h-2v2h-2v2h-4v-2h-2v-2h-2v-2h-2v-2h6zM23 40h20v4h-20z"
    fill, edge, ink = ("url(#p)", "#fff4ef", INK) if main else ("#241531", "#ffadc9", "ffd9e6")
    icon = f'<path d="{arrow}" fill="#{INK}"/>' if main else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide} {HEIGHT}" width="{wide}" height="{HEIGHT}" role="img" aria-label="{text}">'
        '<defs><linearGradient id="p" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffd3cb"/><stop offset=".5" stop-color="#ffadc9"/>'
        f'<stop offset="1" stop-color="#f07fa4"/></linearGradient>{letters.defs()}</defs>'
        f'<rect x="1.5" y="1.5" width="{wide - 3}" height="{HEIGHT - 3}" rx="12" fill="{fill}" stroke="{edge}" stroke-width="{3 if main else 2}"/>'
        f'{icon}<g fill="#{ink}">{line}</g></svg>\n'
    )
