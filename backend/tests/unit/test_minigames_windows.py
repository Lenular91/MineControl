"""What zMenu needs to draw the windows of the games."""

import zipfile
from collections.abc import Iterator
from typing import Any

import yaml

from minecontrol.services import minigames


def _items(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        if "item-model" in node:
            yield node
        for value in node.values():
            yield from _items(value)
    elif isinstance(node, list):
        for value in node:
            yield from _items(value)


def test_a_picture_that_changes_is_drawn_for_each_player() -> None:
    """zMenu only looks for a value in the name, the lines, the material and the amount of an item.

    Without one there, it makes the item once, for nobody: « ofuda_%zmenu_argument_b0% » stays as
    it is, no such picture exists, and everybody sees a sheet of paper.
    """
    changing = 0
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        for name in archive.namelist():
            if "zMenu/inventories/" not in name:
                continue
            for item in _items(yaml.safe_load(archive.read(name))):
                if "%" not in str(item["item-model"]):
                    continue
                changing += 1
                seen = [item.get(key, "") for key in ("name", "lore", "material", "amount")]
                assert "%" in str(seen), f"{name}: {item['item-model']}"
    assert changing > 60
