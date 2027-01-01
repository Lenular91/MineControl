---
name: livraison
description: Use when a finished branch must be reviewed, fully tested, merged, packaged for Linux or announced on Discord.
---
# Deliver a branch

Each of these needs its own clear yes from the user: **push, merge, tag or release, anything on the production server**. A yes for one is
not a yes for the next. Building the Linux package is fine when asked.

1. **Review** `git diff main...HEAD`: bugs, security, personal data, leftovers, docs and changelog. Fix, commit.
2. **Full checks**, together, in the background:
   - backend: `uv run ruff check`, `uv run ruff format --check`, `uv run mypy`, `backend/.venv/Scripts/python -X utf8 tools/dev/suite.py`
   - frontend: `npm run typecheck`, `lint`, `check:contrast`, `npm test`, `npx playwright test`; `npm run api:types` must change nothing
   - if `tools/minigames` changed: a full build without `--cache`, `archive.py diff` must say identical to the committed archive, then the robots
     (`/hanami-verif`)
   A test that runs out of time under load is run again alone. Report any other failure, never hide it.
3. **Linux package**, from a clean commit: keep the last one (`dist/MineControl-linux-<version>-avant.tar.gz`), then
   `scripts\build-linux.cmd`, then `backend/.venv/Scripts/python -X utf8 tools/dev/package.py`. Every line must say `ok`.
4. **Ask** for the merge, saying what was checked and what was not. After the yes:
   `git merge --no-ff <branch> -m "Merge branch '<branch>': <what it brings> [skip ci]"` (several `-m` work, `-F -` does not), then push if it was part of the yes.
   A new texture pack must be on `main` **before** the server is updated.
5. **Update**: give the user the steps of `docs/LINUX.md`, they run them. Migrations make a copy of the base; Hanami has a way back (ADR 0103).
6. **Discord text**, when asked: in French, for the players, not technical. HANAMI's own version number (not MineControl's), what is new to
   play, what was fixed, one line to come and try. Names of channels look like « emoji・nom ». No em dash. Give it in the chat, ready to copy, never post it.

End with a short report: done, checked, not checked, what waits for the user.
