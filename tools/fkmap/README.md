# The map « Hanami, les cinq jardins »

Draws the Fallen Kingdom map shipped with MineControl
([ADR 0067](../../docs/adr/0067-carte-fk-hanami.md)) and writes
`backend/src/minecontrol/assets/hanami.xz`, that `services/fk_hanami.py` turns into a world.

With a Python that has numpy (the backend does not need it), from this folder:

    python build.py                    # checks the map, then writes the shipped file (about 5 minutes)
    python build.py --draft <folder>   # writes it elsewhere, even with faults, with the arrays to look at
    ../../backend/.venv/Scripts/python picture.py   # the top view shown by the application

- `land.py`: shape of the island. Everything is placed in the frame of a petal, then turned five times.
- `ground.py`, `caves.py`, `veins.py`: relief, caverns and ores.
- `wild.py`: the natural caves on several storeys, then the steps and waterfalls that let players
  out of every place they can fall into.
- `ways.py`, `hollows.py`: paths, mines, ramps, chasms, and what lies in the caverns.
- `gardens.py`, `trees.py`, `cover.py`: the camps, the forests and the plants.
- `farms.py`: the pen with animal spawners behind each camp.
- `nether.py`: the closed Nether, checked on its own and written to `hanami_nether.xz`.
- `centre.py`, `hamlets.py`, `glades.py`, `islets.py`, `houses.py`, `kit.py`: buildings and monuments.
- `blocks.py`: each block has two names, one for Minecraft 1.8 and one for 1.20 and later.
- `steady.py`: what Minecraft would change by itself after a while (snow near a lamp, grass under a wall).
- `daylight.py`: a few columns of glass in the crowns made of wool, where monsters would find shade at noon.
- `check.py`: the walk of a player through the finished map. The build stops when a chest cannot be
  reached, when a path or a gallery cannot be followed there and back, or when something would leak, fall
  or burn.
- `pack.py`: the format of the file.

Set `FKMAP_CACHE` to a folder to spare computing the same noise again. The same code draws the same map.
