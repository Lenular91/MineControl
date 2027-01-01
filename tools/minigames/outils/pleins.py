"""The blocks that fill their whole cube: what one cannot see through, and what a lantern can lean on."""

import json
from pathlib import Path

FULL = set(json.loads(Path(__file__).with_name("solid.json").read_text()))
WHOLE = ("cauldron", "composter")  # hollow, but nothing goes through them
