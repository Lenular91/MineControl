"""Draws every picture of README.md and README.fr.md into docs/readme. See README.md."""

import re
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from html import unescape
from pathlib import Path
from typing import NamedTuple

from banner import banner, farewell
from buttons import button
from games import game
from plaques import plaque
from stalls import stall
from texts import BUTTONS, FAREWELL, GAMES, STACK, STALLS, TAGLINE, TITLES
from titles import title

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "readme"
PAGES = {"en": "README.md", "fr": "README.fr.md"}


class Picture(NamedTuple):
    draw: Callable[..., str]
    args: tuple[str, ...]
    words: str  # what it says: the alternative text of the page


def pictures(lang: str) -> dict[str, Picture]:
    """The pictures of one page, by file name."""

    def card(words: tuple[str, list[str]]) -> str:
        name, lines = words
        return name + (" : " if lang == "fr" else ": ") + " ".join(lines)

    out = {
        "banner": Picture(banner, (lang,), "MineControl. " + " ".join(TAGLINE[lang][0])),
        "farewell": Picture(farewell, (lang,), " ".join(FAREWELL[lang])),
    }
    out |= {f"button-{k}": Picture(button, (k, lang), words[lang]) for k, words in BUTTONS.items()}
    out |= {f"title-{k}": Picture(title, (k, lang), words[lang].replace("|", " ")) for k, _, words in TITLES}
    out |= {f"stall-{k}": Picture(stall, (k, lang), card(words[lang])) for k, words in STALLS.items()}
    out |= {f"game-{k}": Picture(game, (k, lang), card(words[lang])) for k, words in GAMES.items()}
    named = {f"{lang}/{name}.svg": picture for name, picture in out.items()}
    return named | {f"stack/{file}.svg": Picture(plaque, (name,), name) for file, name in STACK}


def mistakes(lang: str) -> list[str]:
    """The pictures that a page forgets, or shows without the words drawn on them."""
    page = (ROOT / PAGES[lang]).read_text(encoding="utf-8")
    shown = dict(re.findall(r'<img src="docs/readme/([^"]+)"[^>]* alt="([^"]*)"', page))
    expected = pictures(lang)
    out = [f"no such picture: {file}" for file in shown if file not in expected]
    for file, picture in expected.items():
        if unescape(shown.get(file, "")) != picture.words:
            out.append(f'{file} needs alt="{picture.words}"')
    return [f"{PAGES[lang]}: {line}" for line in out]


def main() -> None:
    drawn = pictures("en") | pictures("fr")
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = {file: pool.submit(picture.draw, *picture.args) for file, picture in drawn.items()}
        for file, job in jobs.items():
            (OUT / file).parent.mkdir(parents=True, exist_ok=True)
            (OUT / file).write_text(job.result(), encoding="utf-8", newline="\n")
    for old in OUT.rglob("*.svg"):
        if old.relative_to(OUT).as_posix() not in drawn:
            old.unlink()
    total = sum((OUT / file).stat().st_size for file in drawn)
    print(f"{len(drawn)} pictures, {total / 1024:.0f} KB, in {OUT}")
    if problems := mistakes("en") + mistakes("fr"):
        raise SystemExit("\n".join(problems))


if __name__ == "__main__":
    main()
