"""Draws the top view of the shipped map for the application, with the application's own relief.

usage, with the Python of the backend: ../../backend/.venv/Scripts/python picture.py [drawing]
"""

import base64
import io
import sys
import tempfile
from pathlib import Path

from minecontrol.services import fk_hanami, fk_terrain
from PIL import Image

PICTURE = Path(__file__).parents[2] / "frontend/public/maps/hanami.webp"
SIZE = 760

if __name__ == "__main__":
    if sys.argv[1:]:
        fk_hanami.ASSET = Path(sys.argv[1])
    side = fk_hanami.plan().side
    area = fk_terrain.Arena(x=0, z=0, side=side, capacity=fk_hanami.CAPACITY)
    with tempfile.TemporaryDirectory() as folder:
        fk_hanami.build("1.21", Path(folder, "main"))
        found = fk_terrain.survey(Path(folder, "main"), "main", [], area)
    print([(site.flag, site.x, site.z, site.radius) for site in found.sites])
    PICTURE.parent.mkdir(exist_ok=True)
    view = Image.open(io.BytesIO(base64.b64decode(found.png.split(",")[-1]))).convert("RGB")
    view.resize((SIZE, SIZE), Image.Resampling.LANCZOS).save(PICTURE, quality=82, method=6)
    print(PICTURE.stat().st_size, "bytes")
