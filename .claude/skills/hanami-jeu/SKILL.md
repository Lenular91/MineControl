---
name: hanami-jeu
description: Use when adding a minigame, a map, a room or an arena to Hanami (tools/minigames), or planning one.
---
# Add a game or a map to Hanami

Read `.claude/rules/hanami.md` first. Agree with the user on the idea, the rules, the number of players and the maps before drawing.
Look at the closest existing game with `git show --stat <commit>` and copy its way of doing:

| Like | Commit |
|---|---|
| more maps for a race | `5f992bb` (elytra), `9ed3177` (boats) |
| a game with fights | `31e295b` (Gun Game, paint, flag) |
| a game with windows, words, turns | `531a273` (Pictionary, telephone) |

## Another map of a game

1. Its drawing: a new module, with the shared tools (`relief.py`, `pistes.py`, `sculpte.py`, `decor.py`...).
2. `arenas.py`: an entry at the end of `maps` of the game (name, `about`, `at` or the end of `ROW`, `best` for a race).
   More than 6 maps do not fit the window.
3. `atelier.py` (who draws it), `ciel.py` (its sky), `vignettes.py` (its picture), then what belongs to the game: `voltige.py`,
   `bateaux.py`, `puits.py`...
4. Checks that stop the build when the map cannot be played: reachable, lit, no way out, possible for a player.

## A new game: also

5. `arenas.py` (`GAMES`), the rules in their own module, `build.py` (calls, icon, order).
6. `hub.py` (`QUARTERS`: the first free place of its family), `hud.py` (icon), `profil.py` (achievements, at the end),
   and if needed `fenetres.py`, `fondateur.py`, `structures.py`, `duels.py` (everything with fights).
7. `tools/robots`: its sheet, `win` at least, `both` and `late` when they can happen. A test fails without it.
8. Must work: leaving, a lost connection, a visitor, replay, groups, odd numbers of players, 2 players.

## Then, for both

9. Tests: the game's own file, and the counts in `test_minigames_create.py`, `_maps`, `_duels`, `_evening`, `_groups`, `_places`.
10. `REVISION` and `MAP` in `build.py`, then `/hanami-verif`.
11. Docs: an ADR (next number, listed in `docs/adr/README.md`), `tools/minigames/README.md`, `docs/GUIDE.md`, `docs/ROADMAP.md`,
    `CHANGELOG.md`, and `tools/readme/texts.py` with its cards (`docs/DEVELOPMENT.md`, « Modifier le README »).
12. Commit the sources as you go, the archive and its new pack once at the end.

The user judges the look: say what to visit, do not send screenshots.
