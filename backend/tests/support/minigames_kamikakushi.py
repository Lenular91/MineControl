"""The functions and the words of Kamikakushi."""

import re

from support.minigames_pack import _data_pack

GAME = "kamikakushi"


def _function(name: str) -> str:
    return _data_pack()[f"function/{GAME}/{name}.mcfunction"]


def _all() -> dict[str, str]:
    home = f"function/{GAME}/"
    return {k.removeprefix(home)[:-11]: v for k, v in _data_pack().items() if k.startswith(home)}


def _spoken(name: str) -> str:
    """A function with the words of its notices, each one where it is said."""

    def said(call: re.Match[str]) -> str:
        return _function(call[1]).splitlines()[0]

    return re.sub(rf"function minijeux:{GAME}/(avis_\w+)", said, _function(name))
