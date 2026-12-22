# Minigames bundle

Draws the lobby and the arenas, then writes the two files MineControl needs
([ADR 0053](../../docs/adr/0053-mini-jeux.md)):

- `backend/src/minecontrol/assets/minigames.zip`: settings and data pack
- `resource-packs/minijeux-<checksum>.zip`: icons and font, downloaded by players

Run from the repository root, with a folder holding the four plugin jars
(the versions listed in `PLUGINS`, from Modrinth):

    backend/.venv/Scripts/python tools/minigames/build.py <folder>

Raise `REVISION` in `build.py` with every change: MineControl then offers the
update to existing servers ([ADR 0054](../../docs/adr/0054-panneau-soiree.md)).
Raise `MAP` too when the drawn map changes. Keep the published
resource packs: existing servers still point to them.
