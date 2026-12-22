"""The two READMEs are the public page of the project: no broken picture, link or section."""

import re
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("name", ["README.md", "README.fr.md"])
def test_local_links_lead_somewhere(name: str) -> None:
    page = (ROOT / name).read_text(encoding="utf-8")
    links = re.findall(r'(?:href|src)="([^"]+)"', page) + re.findall(r"\]\(([^)]+)\)", page)
    broken = []
    for link in links:
        path, _, section = unquote(link).partition("#")
        if link.startswith("http"):
            continue
        if path and not (ROOT / path).is_file():
            broken.append(link)
        # A mark on the link around a drawn title is only as tall as a line of text, at the
        # bottom of the picture: GitHub would stop there, with the title behind its own bar.
        if not path and not re.search(rf'<(?:p|details) id="{re.escape(section)}"', page):
            broken.append(link)
    assert len(links) > 50
    assert broken == []
