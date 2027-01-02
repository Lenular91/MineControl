---
name: hanami-jeu
description: Use when adding a minigame, a map, a room or an arena to Hanami (tools/minigames), or planning one.
---
# Add a game or a map to Hanami

Read `.claude/rules/hanami.md` first. Agree with the user on the idea, the rules, the number of players and the maps before drawing.
Then copy the folder of the closest game in `tools/minigames/jeux/`, and read how it was added: `git show --stat <commit>`. Files had other
names before the ADR 0106, whose table says where they went.

| Like | Folder | Added by |
|---|---|---|
| a race with several maps | `elytres`, `bateaux` | `5f992bb`, `9ed3177` |
| a fight between teams | `peinture`, `banniere` | `31e295b` |
| windows, words, turns | `pictionary`, `telephone` | `531a273` |

## Another map of a game

1. `jeux/<id>/<map>.py`: its drawing, with the tools of `outils/dessin/`. It receives the plan (`g`), returns the blocks, and adds to `g` the
   places that the rules need.
2. `jeux/<id>/fiche.py`: an entry **at the end** of `maps`, with what differs from the first one: name, `draw`, `about`, `sky`, `best` for a race, `at`
   (or its name at the end of `ROW`, in `jeux/liste.py`). Six maps a page, the pages make themselves.
3. `jeux/<id>/images/carte_<n>.png`: its picture (else a scene in `jeux/<id>/vignettes.py`). `jeux/<id>/ciel.py`: its sky, if it is a new one.
4. Checks that stop the build when the map cannot be played: reachable, lit, no way out, possible for a player.

## A new game

1. `jeux/<id>/`: `fiche.py` (the words are in `jeux/cles.py`), `regles.py` (what it may offer is at the top of `moteur/regles.py`), its map.
2. `jeux/liste.py`: its name **at the end** of `GAMES_IN_ORDER`.
3. `jeux/<id>/images/`, all optional: `banniere.png` (344 x 46), `icone.png` (~44), `carte.png` (168 x 78) or `carte_<n>.png` (100 x 44). The
   windows make themselves from the sheet; the build says which text is too long. Prompts for the drawings: `docs/MENUS-HANAMI.md`.
4. Only if it needs them: an icon (`rendu/hud.py`), an achievement (at the end of `lobby/profil.py`), a `short` name for its card.
   Without a free place for its family (`QUARTERS`, `lobby/hub.py`), it has no gate: its guide and the compass lead to it.
5. What two games need goes to `outils/`: a game never imports another one.
6. `tools/robots`: its sheet, `win` at least, `both` and `late` when they can happen. A test fails without it.
7. Must work: leaving, a lost connection, a visitor, replay, groups, odd numbers of players, 2 players.

## Then, for both

1. Tests: the game's own file, and its line in `backend/tests/support/minigames_games.py`, by hand: never read from the archive.
2. `REVISION` and `MAP` in `build.py`, then `/hanami-verif`. While you try things, `build.py --cache` only draws what changed.
3. Docs: an ADR (next number, listed in `docs/adr/README.md`), `docs/GUIDE.md`, `docs/ROADMAP.md`, `CHANGELOG.md`, and `tools/readme/texts.py` with
   its cards (`docs/DEVELOPMENT.md`, « Modifier le README »).
4. Commit the sources as you go, the archive and its new pack once at the end, from a build without `--cache`.

The user judges the look: say what to visit, do not send screenshots.
