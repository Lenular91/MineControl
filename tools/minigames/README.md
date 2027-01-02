# Minigames bundle

Draws the lobby and the arenas, then writes the two files MineControl needs
([ADR 0053](../../docs/adr/0053-mini-jeux.md)):

- `backend/src/minecontrol/assets/minigames.zip`: settings and data pack
- `resource-packs/minijeux-<checksum>.zip`: icons and font, downloaded by players

## Build

Run from the repository root, with a folder holding the five plugin jars
(the versions listed in `PLUGINS`, in `moteur/archive.py`, from Modrinth):

    backend/.venv/Scripts/python -X utf8 tools/minigames/build.py <folder>

| Option | What it does |
|---|---|
| none | draws every map again. **The only build that may be committed or delivered** |
| `--cache` | uses again the maps that have not changed since the last `--cache` build: for trials |
| `--clear-cache` | forgets these maps, then stops |

The same sources give the same bytes, with the cache or without it. `tools/dev/archive.py diff` tells what changed.

## Where things are

| Folder | What | Look there for |
|---|---|---|
| `build.py` | the order of the steps, `REVISION`, `MAP`, the options | |
| `jeux/<id>/` | everything that belongs to one game | `fiche.py` (its sheet), `regles.py` (its rules), its map, its windows |
| `jeux/liste.py` | the games in order, their rooms and maps, the families | |
| `jeux/cles.py` | every word a sheet may say, and what it means | |
| `moteur/` | the engine: what happens to any game | arenas that sleep, rooms, ticks, structures, skies, the cache |
| `lobby/` | the lobby and who walks there | the square, characters, guides, the compass (`catalogue.py`), profile, groups, founder's menu |
| `rendu/` | what is shown over the world | bars, icons, windows, menus; the windows: `cadre.py` (a window: its drawings and its clicks), `pieces.py` (what they are made of) |
| `images/` | what a person drew for the windows | banners (344 by 46), icons, rewards, all at two points for a pixel of the window; those of one game are in `jeux/<id>/images/` |
| `outils/dessin/` | drawing tools that several maps share | trees, houses, tracks, flight, sculptures |
| `outils/regles/` | rules that several games share | fights, races, shops, the canvas, creatures |

A game never imports another one. What two games need goes to `outils/`. The engine finds what a game offers by itself: the list
is at the top of `moteur/regles.py`. The first line of each file says what it holds.

## Add a game

1. `jeux/<id>/fiche.py`: its sheet, a plain `JEU = dict(...)`. Copy the one of the closest game. A wrong or missing word stops
   the build, which says which one.
2. `jeux/<id>/<map>.py`: a function that receives the plan (`g`), returns the blocks, and adds to `g` the places the rules
   need. The sheet names it: `draw="jeux.<id>.<map>:<function>"`. It sees only the words of `READ` (`moteur/plan.py`).
3. `jeux/<id>/regles.py`: `rules(g, kit)`, then what it needs among `second_line`, `profile`, `decor`...
4. `jeux/liste.py`: its name **at the end** of `GAMES_IN_ORDER`. Its rooms and maps at the end of `ROW`, unless they say
   their place with `at`.
5. `REVISION` and `MAP` in `build.py`.

Its windows make themselves. Its own pictures go to `jeux/<id>/images/` and all are optional (the head of `rendu/cadre.py` lists them,
[MENUS-HANAMI](../../docs/MENUS-HANAMI.md) has the prompts).

Only if it needs them: a new icon (`rendu/hud.py`), an achievement (at the end of the list in `lobby/profil.py`), a short name for its card
(`short`, when the build says that the name is too long). The pages of the compass, of the profile and of the founder make themselves. The lobby
has 28 places: a game that comes after has no gate, its guide, its case and the compass lead to it
([ADR 0107](../../docs/adr/0107-des-menus-sans-limite.md)). `tools/dev/catalogue.py` makes a copy with 50 or 100 games. The tests, the robots
and the texts are in the skill `/hanami-jeu`.

Worlds keep the numbers of the arenas, of the achievements and of the records: **add at the end, never reorder, never move an arena**.

## The cache

Kept in `.cache/`, out of git, one file for each map ([ADR 0106](../../docs/adr/0106-generateur-range-par-jeu.md)). A map is used again only if nothing it is made of has
changed: what its sheet tells the drawing, the text of every module that the drawing can reach, the data files beside them, the versions of Python
and of zlib. So a change of rules, of texts or of windows draws nothing again; a change in a tool draws again the maps that use it. A file that is damaged, unfinished or unknown is refused, and the map is drawn.
At the end, the build says which maps it drew, and why.

## What stops the build

- **Any map**: a duel whose map uses a block that players can place (they could break it), or a drawing that reads a word it does not receive.
- **Jump**: a jump too long, blocked, or that can be skipped.
- **Hide and Seek**: a place too dark or out of bounds, a closed house, an object too rare to hide among.
- **Murder, Loup-garou, Hanako, Kamikakushi**: a place, a locker or a passage that nobody can reach, a dark corner, a room with a single way out.
- **Build Battle**: a plot that is not flat and empty, a hole between two rooms.
- **Dropper**: a well that a simulated player cannot finish. `jeux/dropper/chute.py` tells how hard each one is.
- **Block Party**: too few floors on which every player can reach the colour.
- **Boat race**: ice that is blocked, a gate askew. **Elytra race**: a race that a glider cannot fly whole (`outils/dessin/plane.py`).
- **Vol de bannière, L'imposteur**: a way that is closed.

## Good to know

- **Lobby**: `QUARTERS` lists the places of each family, around one square. Nothing may hide them from its middle
  ([ADR 0085](../../docs/adr/0085-grande-place-du-hub.md)).
- **Arenas that sleep**: `moteur/veille.py` wakes one up when somebody asks for it. What an arena does at each tick goes to its own
  `arene/<id>_tic`, once a second to `arene/<id>_sec`. Nothing that always runs may name an arena
  ([ADR 0099](../../docs/adr/0099-cartes-endormies.md), [ADR 0100](../../docs/adr/0100-travail-des-arenes.md)).
- **Shared code**: `moteur/partage.py` keeps once what the arenas of a game have in common, and stops the build if one of their functions is no
  longer the same afterwards ([ADR 0101](../../docs/adr/0101-des-arenes-par-centaines.md)).
- **Maps as structures**: `moteur/structures.py`, so that the server does not keep hundreds of thousands of commands in memory
  ([ADR 0070](../../docs/adr/0070-cartes-en-structures.md)).
- **What a player types never runs**: `outils/regles/toile.py` reads it letter by letter.
- **Sounds and faces of Kamikakushi**: `sons.py` and `visages.py` write them in the folders of the same names; the build only reads them.
- **Try one module alone**: from this folder, `python -X utf8 -m jeux.dropper.chute`, and so on.
- **Texture pack**: under 5 MB. The build warns from 4.5 MB and stops at 5 (`moteur/archive.py`). A new icon, item or window gives a new pack: push it to `main` before players need it, and keep the old
  ones, existing servers still point to them.
- **Numbers of `build.py`**: raise `REVISION` with every change, MineControl then offers the update to existing servers
  ([ADR 0054](../../docs/adr/0054-panneau-soiree.md)). Raise `MAP` when a drawn map changes, and set `COURSE` (Jump) or `WELLS_MAP` (Dropper) to the same number when the
  course itself changed: its best times then start again.
- **Each game**: its decision is in `docs/adr/`. The records before the 106 name the files as they were then, in one folder: the ADR 0106 says where they went.
