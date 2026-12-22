"""Text as drawings: an SVG shown as a picture cannot use the fonts of the page."""

import io
from functools import cache
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

FONTS = Path(__file__).parent / "fonts"
TITLE = "kaisei-tokumin.woff2"
TEXT = "zen-maru-gothic.woff2"


@cache
def _load(name: str) -> tuple[TTFont, hb.Font, int]:
    font = TTFont(FONTS / name)
    font.flavor = None  # the shaper reads plain fonts only
    plain = io.BytesIO()
    font.save(plain)
    return font, hb.Font(hb.Face(plain.getvalue())), font["head"].unitsPerEm


def _shape(text: str, name: str) -> list[tuple[str, int, int, int]]:
    """Each letter of the line: its name, its advance and its offset."""
    font, shaper, _ = _load(name)
    buffer = hb.Buffer()
    text = text.replace("'", "\N{RIGHT SINGLE QUOTATION MARK}")
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(shaper, buffer, {"kern": True, "liga": True, "palt": True})
    missing = {text[info.cluster] for info in buffer.glyph_infos if info.codepoint == 0}
    if missing:
        raise ValueError(f"{name} cannot write {sorted(missing)}: add them to the font (README.md)")
    order = font.getGlyphOrder()
    placed = zip(buffer.glyph_infos, buffer.glyph_positions, strict=True)
    return [(order[info.codepoint], pos.x_advance, pos.x_offset, pos.y_offset) for info, pos in placed]


def width(text: str, size: float, name: str = TITLE) -> float:
    return sum(advance for _, advance, _, _ in _shape(text, name)) * size / _load(name)[2]


def _numbers(values: list[int]) -> str:
    return str(values[0]) + "".join(str(n) if n < 0 else f" {n}" for n in values[1:])


def _drawing(name: str, letter: str, grid: int) -> str:
    """The outline of a letter, with short relative commands. ``grid``: font units per step."""
    glyphs = _load(name)[0].getGlyphSet()
    pen = DecomposingRecordingPen(glyphs)
    glyphs[letter].draw(pen)
    out: list[str] = []
    at = start = (0, 0)

    def snap(point: tuple[float, float]) -> tuple[int, int]:
        return round(point[0] / grid), round(-point[1] / grid)

    def add(command: str, *points: tuple[int, int]) -> None:
        nonlocal at
        out.append(command + _numbers([p[axis] - at[axis] for p in points for axis in (0, 1)]))
        at = points[-1]

    for op, args in pen.value:
        if op == "moveTo":
            start = snap(args[0])
            add("m", start)
        elif op == "lineTo":
            if snap(args[0]) != at:
                add("l", snap(args[0]))
        elif op == "curveTo":
            add("c", *(snap(p) for p in args))
        elif op == "qCurveTo":
            for k, control in enumerate(args[:-1]):
                after = args[k + 1]
                middle = ((control[0] + after[0]) / 2, (control[1] + after[1]) / 2)
                add("q", snap(control), snap(after if k == len(args) - 2 else middle))
        else:
            out.append("z")
            at = start
    return "".join(out).replace("m", "M", 1)


class Lettering:
    """The lines of text of one picture: each letter is drawn once, then reused."""

    def __init__(self, grid: int = 4) -> None:
        self.grid = grid
        self.ids: dict[tuple[str, str], str] = {}
        self.drawings: list[str] = []

    def line(
        self,
        text: str,
        x: float,
        y: float,
        size: float,
        name: str = TITLE,
        anchor: str = "start",
        room: float = 1000,
    ) -> str:
        """A line of text, its baseline at y. ``room``: the widest it may be."""
        if width(text, size, name) > room:
            raise ValueError(f"too long for its picture, shorten it in texts.py: {text}")
        if anchor != "start":
            x -= width(text, size, name) * (0.5 if anchor == "middle" else 1)
        out, pen = [], 0
        for letter, advance, dx, dy in _shape(text, name):
            key = (name, letter)
            if key not in self.ids:
                drawing = _drawing(name, letter, self.grid)
                self.ids[key] = f"g{len(self.ids)}" if drawing else ""
                if drawing:
                    self.drawings.append(f'<path id="{self.ids[key]}" d="{drawing}"/>')
            if self.ids[key]:
                left, down = round((pen + dx) / self.grid), round(-dy / self.grid)
                place = (f' x="{left}"' if left else "") + (f' y="{down}"' if down else "")
                out.append(f'<use href="#{self.ids[key]}"{place}/>')
            pen += advance
        scale = size * self.grid / _load(name)[2]
        return f'<g transform="translate({x:.2f} {y:g})scale({scale:.5f})">{"".join(out)}</g>'

    def defs(self) -> str:
        return "".join(self.drawings)
