"""A link from a folder to somewhere else, as each system makes them."""

import sys
from pathlib import Path


def link(target: Path, place: Path) -> None:
    if sys.platform == "win32":  # a junction: symbolic links need special rights there
        import _winapi

        _winapi.CreateJunction(str(target), str(place))
    else:
        place.symlink_to(target)
