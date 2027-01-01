---
paths:
  - "tools/minigames/**"
  - "tools/robots/**"
  - "backend/tests/unit/test_minigames_*.py"
  - "backend/src/minecontrol/services/minigames*.py"
---
# Hanami, the minigames server

`tools/minigames/README.md` says which file holds what: search it, do not read it whole. New game or map: `/hanami-jeu`.
After a change: `/hanami-verif`.

- **Tests read the built archive, not the sources.** Rebuild before testing (2 min 30, in the background):
  `backend/.venv/Scripts/python -X utf8 tools/minigames/build.py <folder of the five plugin jars>`. The same sources give the same bytes.
- A test that creates a server uses the fixture `small` (`backend/tests/support/minigames_server.py`): the whole archive is
  thousands of files, slow to write. Read what the games hold with `support/minigames_pack.py`: it opens the real one once.
- In `build.py`, raise `REVISION` with every change, and `MAP` too when a drawn map changes.
- Commit the archive once per branch, at the end: each version adds about 33 MB to the repository for ever.
- Players download the texture pack from `main` on GitHub: a new pack works only once pushed. Keep the old packs.
- Limits: 100,000 function lines (`tools/dev/archive.py size`), 36 places in the lobby, 27 games in the founder's list,
  6 maps in a game's window, 999 arenas, 3.5 MB for
  the texture pack.
- Existing arenas never move: a new one goes at the end of `ROW`, or says its place with `at`.
- Worlds keep the numbers of achievements, arenas and records: add at the end, never reorder.
- Nothing that always runs may name an arena: what an arena does goes to its own `arene/<id>_tic` or `_sec` (ADR 0100).
- A new score per arena needs a name of its own: BedWars and Rush already use `#<id>_ev`.
- zMenu makes an item once when only its `item-model` holds a changing value: `fenetres.alive()` puts the value in the name.
- Minecraft shows `sidebar.team.<colour>` to every team of that colour on the whole server: show such a list only during the game.
- What a player types never runs as a command (`toile.py` reads it letter by letter).
- Everything keeps the Hanami style, and texts shown to players are in French.
- Ruff on the generator: `--select F` only. Do not cut the long `rules()` functions.
