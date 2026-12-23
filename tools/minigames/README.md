# Minigames bundle

Draws the lobby and the arenas, then writes the two files MineControl needs
([ADR 0053](../../docs/adr/0053-mini-jeux.md)):

- `backend/src/minecontrol/assets/minigames.zip`: settings and data pack
- `resource-packs/minijeux-<checksum>.zip`: icons and font, downloaded by players

Run from the repository root, with a folder holding the four plugin jars
(the versions listed in `PLUGINS`, from Modrinth):

    backend/.venv/Scripts/python tools/minigames/build.py <folder>

The Jump's course is in `jump.py`. The build stops if one of its jumps is too long
or blocked. The village of Hide and Seek is in `village.py` and its rules in
`hide.py`: the build stops if a place is too dark or out of bounds, a house is
closed, or an object is too rare to hide among. The inn of Murder is in `ryokan.py`
and its rules in `murder.py`: the build stops if a room has a single way out, a
corner is dark or a secret passage cannot be reached. The hamlet of Loup-garou is in
`hameau.py` and its rules in `loup.py`: the build stops if a place cannot be reached
or is dark. The rooms of Build Battle are in `jardins.py` and its rules in
`batir.py`: the build stops if a plot is not flat and empty or if a wall
between two rooms has a hole. The wells of the Dropper are in `puits.py`: the build
stops if a simulated player cannot reach the water of one, and `chute.py` tells how hard
they are. The pool of Dé à coudre is
in `bassin.py` and its rules in `plongeon.py`.

A new icon or item in `hud.py` changes the resource pack: push it to `main` before
players need it.

Raise `REVISION` in `build.py` with every change: MineControl then offers the
update to existing servers ([ADR 0054](../../docs/adr/0054-panneau-soiree.md)).
Raise `MAP` too when the drawn map changes, and set `COURSE` (or `WELLS_MAP`, for the
Dropper) to the same number
when the course itself changed: its best times then start again. Keep the published
resource packs: existing servers still point to them.
