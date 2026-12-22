"""Rounds the corners of screenshots, in place: python tools/readme/frame.py docs/images/server.png"""

import sys

from PIL import Image, ImageDraw

RIM = (127, 87, 137)
FINE = 4  # drawn larger, then reduced, for smooth corners


def frame(path: str) -> bool:
    """Whether the picture changed: one that is already rounded stays as it is."""
    with Image.open(path) as opened:
        picture = opened.convert("RGBA")
    if picture.getpixel((0, 0))[3] == 0:
        return False
    w, h = picture.size
    radius, line = round(w * 0.0165) * FINE, max(2, round(w / 720)) * FINE
    large = (0, 0, w * FINE - 1, h * FINE - 1)
    mask, rim = (Image.new("L", (w * FINE, h * FINE)) for _ in range(2))
    ImageDraw.Draw(mask).rounded_rectangle(large, radius, fill=255)
    ImageDraw.Draw(rim).rounded_rectangle(large, radius, outline=255, width=line)
    picture.paste(RIM, mask=rim.resize((w, h), Image.Resampling.BOX))
    picture.putalpha(mask.resize((w, h), Image.Resampling.BOX))
    picture.save(path, optimize=True)
    return True


if __name__ == "__main__":
    for file in sys.argv[1:]:
        print(file, "rounded" if frame(file) else "already rounded")
