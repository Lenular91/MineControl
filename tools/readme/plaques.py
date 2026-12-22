"""The technologies, on small votive plaques: the wooden "ema" that visitors hang at a shrine."""

from art import INK, Art, mix
from lettering import TEXT, Lettering, width

H = 29
SIZE = 17
WOOD = "e9c088"


def plaque(name: str) -> str:
    w = round((width(name, SIZE, TEXT) + 34) / 2)
    art = Art(w, H)
    middle = (w - 1) / 2
    for x in range(1, w - 1):
        top = 7 + round(abs(x - middle) / middle * 4)
        art.rect(x, top, x, H - 2, WOOD)
        art.rect(x, top, x, top + 1, "7d3b3a")
        art.dot(x, top + 2, mix(WOOD, "7d3b3a", 0.45))
        art.dot(x, H - 2, "a8703f")
    for k, y in enumerate((14, 18, 21, 24)):  # the grain of the wood
        art.rect(4 + (k * 13) % (w // 2), y, 4 + (k * 13) % (w // 2) + w // 3, y, mix(WOOD, "ffffff", 0.28))
    art.rect(1, 12, 1, H - 2, mix(WOOD, "ffffff", 0.35))
    art.rect(w - 2, 12, w - 2, H - 2, "c08a52")
    left = int(middle)
    for side, x in ((-1, left), (1, w - 1 - left)):  # the red cord and its bow
        art.rect(x, 1, x, 9, "d43a35")
        art.dot(x + side, 3, "ef5a45")
        art.dot(x + side * 2, 2, "ef5a45")
        art.dot(x + side * 3, 3, "d43a35")
        art.dot(x + side * 2, 4, "d43a35")
    letters = Lettering()
    text = letters.line(name, w, 45, SIZE, TEXT, "middle")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w * 2} {H * 2}" width="{w * 2}" height="{H * 2}" '
        f'role="img" aria-label="{name}"><style>.s{{image-rendering:pixelated}}</style><defs>{letters.defs()}</defs>'
        f'<image class="s" width="{w * 2}" height="{H * 2}" href="{art.uri()}"/><g fill="#{INK}">{text}</g></svg>\n'
    )
