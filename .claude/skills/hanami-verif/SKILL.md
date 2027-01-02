---
name: hanami-verif
description: Use when a change of tools/minigames or tools/robots must be built, compared with the version before, tested, played by robots or measured.
---
# Check a change of Hanami

`PY` is `backend/.venv/Scripts/python -X utf8`, from the root. Use the cheapest step that can prove the change, and run the long
ones in the background.

| Step | Command | Time |
|---|---|---|
| 1. Real mistakes | `cd backend && uv run ruff check --select F ../tools/minigames` | 1 s |
| 2. Build | `PY tools/minigames/build.py <plugins>`, with `--cache` while you try things | 2 min 30 |
| 3. Compare | `PY tools/dev/archive.py diff`, then `--show <words>` | 2 s |
| 4. Tests | `PY tools/dev/suite.py minigames` (one game: `cd backend && uv run pytest tests/unit/test_minigames_<game>.py`) | 4 min |
| 5. Play | `PY tools/robots/campaign.py --data <profile> --server <id> --arenas rush,rush_s2` | 1 min |
| 6. Measure | `PY tools/robots/perf.py ...`, `PY tools/dev/archive.py size` | 20 min |

- `<plugins>`: a folder with the five jars (`PLUGINS` in `moteur/archive.py`), outside git: `dist/outils-session/plugins` if it is there, else
  download those exact versions from Modrinth.
- `--cache` draws again only the maps that changed, and says which ones and why. Before a commit of the archive or a delivery: a build **without** it.
- One module alone, from `tools/minigames`: `python -X utf8 -m jeux.dropper.chute`.
- **Tidying the code must give « identical, byte for byte ».** For a change that is meant, every changed file must be one you expected.
- Play the touched games only, every arena (30 minutes) before a delivery. `<profile>` is a test profile with a minigames server:
  reuse one of a temporary folder, or make one as `tools/robots/README.md` says. Never the user's servers.
- Several trials: keep the server open with `PY tools/dev/server.py keep` in the background, then `say`, `window`, `lists`, and `--attach`
  for the robots. End with `server.py stop`.
- Windows: `PY tools/dev/planche.py <plugins> <file.png> --only jeux profil --scale 3 [--no-pack]` draws them from the sources in 30 s; then
  `tools/robots/menus.py --what own,every,files` opens them all. The impostor: `PY tools/dev/furniture.py` (overlaps).
- Measures: before and after in the same session, on the same server. This kind of PC varies by 30 % from one hour to the next.
- Delete the folders you made. Report numbers that you saw, and what was not tried.
