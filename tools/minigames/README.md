# Minigames bundle

Draws the lobby and the arenas, then writes the two files MineControl needs
([ADR 0053](../../docs/adr/0053-mini-jeux.md)):

- `backend/src/minecontrol/assets/minigames.zip`: settings and data pack
- `resource-packs/minijeux-<checksum>.zip`: icons and font, downloaded by players

Run from the repository root, with a folder holding the four plugin jars
(the versions listed in `PLUGINS`, from Modrinth):

    backend/.venv/Scripts/python tools/minigames/build.py <folder>

The lobby is in `hub.py`. `QUARTERS` lists the places of each family of games: a new game takes the first free one of its
family, which is a small garden until then. The places stand around one square, a side for each
family, and nothing may hide them from its middle. The names of the families and the way there from the compass are in
`quartiers.py` ([ADR 0085](../../docs/adr/0085-grande-place-du-hub.md)).

An arena sleeps until somebody asks for it: `veille.py` wakes it up and lets it go ([ADR 0099](../../docs/adr/0099-cartes-endormies.md)).
What an arena does at each tick goes to its own `arene/<id>_tic`, and once a second to `arene/<id>_sec`. Nothing that always runs
may name an arena. `partage.py` keeps once what the arenas of a game have in common, and the build stops if one of their
functions is no longer the same afterwards ([ADR 0100](../../docs/adr/0100-travail-des-arenes.md)).

A new room or map goes at the end of `ROW` in `arenas.py`, unless it says its own place (`at`): the arenas that exist never move. Maps
that only differ by their numbers share their code by themselves. The numbers of the arenas, of their balconies and of
what a window asks for are in `numeros.py` ([ADR 0101](../../docs/adr/0101-des-arenes-par-centaines.md)).

The Jump's course is in `jump.py`. The build stops if one of its jumps is too long
or blocked. The village of Hide and Seek is in `village.py` and its rules in
`hide.py`: the build stops if a place is too dark or out of bounds, a house is
closed, or an object is too rare to hide among. The inn of Murder is in `ryokan.py`
and its rules in `murder.py`: the build stops if a room has a single way out, a
corner is dark or a secret passage cannot be reached. The hamlet of Loup-garou is in
`hameau.py` and its rules in `loup.py`: the build stops if a place cannot be reached
or is dark. The school of Hanako is in `ecole.py`, its rules in `hanako.py` and its ghost in `fantome.py`: the
build stops if a room, a locker or one of the ghost's ways is blocked
([ADR 0074](../../docs/adr/0074-hanako.md)). The train and the forest of Kamikakushi are in `foret.py`, its rules in
`kamikakushi.py`, its puzzles in `enigmes.py` and its burrow in `terrier.py`. Its last four chapters are drawn over the forest by
`bourg.py`, with their rules in `chapitres.py` ([ADR 0081](../../docs/adr/0081-kamikakushi-la-suite.md)). The creatures of both games are drawn in
`monstres.py` with the bones and the moves of `sculpture.py`
([ADR 0077](../../docs/adr/0077-creatures-et-enigmes.md)). Its sounds and its faces are made by
`sons.py` and `visages.py` into the folders of the same names; the build only reads them, and stops if a place of the
story cannot be reached ([ADR 0076](../../docs/adr/0076-kamikakushi.md)). What it writes in the middle of the screen, and its
notebook, are in `avis.py` ([ADR 0083](../../docs/adr/0083-messages-de-kamikakushi.md)). Both games share the lamp of `lampe.py`. The rooms of Build Battle are in `jardins.py` and its rules in
`batir.py`: the build stops if a plot is not flat and empty or if a wall
between two rooms has a hole. The wells of the Dropper are in `puits.py`: the build
stops if a simulated player cannot reach the water of one, and `chute.py` tells how hard
they are. The pool of Dé à coudre is
in `bassin.py` and its rules in `plongeon.py`. The stage of Block Party is in `estrade.py`, its floors in `motifs.py` and its
rules in `bal.py`: the build stops if a round leaves too few floors on which every player can reach the colour
([ADR 0086](../../docs/adr/0086-block-party.md)).
The six tracks of the boat race are in `circuit.py`, `neige.py`, `matsuri.py`, `cratere.py`, `fonds.py` and `galaxie.py`, laid along a line
with the tools of `pistes.py`, and its rules in `bateaux.py`: the build stops if the ice is
blocked or a gate is askew ([ADR 0080](../../docs/adr/0080-course-de-bateaux.md), [ADR 0096](../../docs/adr/0096-six-pistes-de-bateau.md)).
`glace.py` draws the clear ice of the texture pack. The six maps of the elytra race are in `vallee.py`, `dragon.py`, `gorge.py`, `neo.py`, `geant.py` and `yomi.py`. The last four share
the tools of `relief.py`; the first two have their
landmarks in `merveilles.py`, `tempete.py` and `abysses.py`, carved with the tools of `sculpte.py`. `plane.py` computes the flight as the game
does: the build stops if a glider cannot fly the whole race, cannot start again from one of the rings, or is thrown too high by a wind. The rules are in `voltige.py`
([ADR 0087](../../docs/adr/0087-course-en-elytres.md), [ADR 0097](../../docs/adr/0097-six-cartes-elytres.md)).

BedWars, Rush, Shiro, Hikabrain and The Towers share `duels.py` (teams, deaths, explosions,
cleaning of the map, challenge against the clock), `boutique.py` (the shop) and `metal.py`
(forges, rare stones, shopkeepers, calendar). Their own rules are in `bedwars.py`,
`rush.py`, `tours.py` (Shiro), `hikabrain.py` and `towers.py`, their maps in `iles.py`,
`rivages.py`, `donjons.py`, `passerelle.py` and `pagodes.py`, drawn with the tools of `decor.py` under the skies of
`ciel.py`. The build stops if one of these maps uses a block that players can place:
they could break it.

`bassins.py` holds the dives that Shiro and The Towers share.

Three more games fight with the rules of `duels.py`. Gun Game has its rules in `armes.py`, the look of its weapons in
`armurerie.py` and its map in `forges.py` ([ADR 0088](../../docs/adr/0088-gun-game.md)). Bataille de peinture has its rules in
`peinture.py` and its map in `encre.py` ([ADR 0089](../../docs/adr/0089-bataille-de-peinture.md)). Vol de bannière has its rules in
`etendard.py` and its map in `saisons.py`, of which only one half is drawn: the build stops if one of its ways is closed
([ADR 0090](../../docs/adr/0090-vol-de-banniere.md)).

The two drawing games share the canvas of `toile.py`, painted from afar, the pictures of its tools in `trousse.py` and
their maps in `peintres.py`. Pictionary has its rules in `pictionary.py` and its words in `mots.py`
([ADR 0091](../../docs/adr/0091-pictionary.md)), the drawn telephone in `telephone.py`
([ADR 0092](../../docs/adr/0092-telephone-dessine.md)). What a player types never runs: `toile.py` reads it letter by letter.

The impostor has its rules in `imposteur.py`: who is who, the blade, the meetings, the exile. The sixteen tasks are in
`besognes.py` and their drawn windows in `epreuves.py`, the sabotages in `sabotages.py`, the map, the mirrors and the secret
passages in `guet.py`. The flying ship is drawn by `navire.py`, which stops the build if a player could not walk everywhere, and its
furniture is made of the 3D models of `mobilier.py`. `ombres.py` holds the clothes and the items that only their
owner sees, `annonces.py` the great titles, the gauges and the needles
([ADR 0093](../../docs/adr/0093-l-imposteur.md), [ADR 0098](../../docs/adr/0098-l-imposteur-sur-un-navire.md)).

Some games have several maps, listed by `maps` in `arenas.py`: each is an arena too. The other
levels of the Dropper are in `gouffres.py`, the other courses of the Jump in `parcours.py` (the
build stops if a jump can be skipped), the other places of Hide and Seek in `port.py` and
`maudit.py`. `cartes.py` writes the choice of the map, `vignettes.py` its pictures.

`atelier.py` makes the drawings on eight processes. `structures.py` turns them into structures, so
that the server does not keep hundreds of thousands of commands in memory, and cuts the large ones in pieces
([ADR 0070](../../docs/adr/0070-cartes-en-structures.md)).

These games have several rooms, listed by `ROOMS` in `arenas.py`: each is an arena
with its own functions, drawn from the same map a little further east. `salles.py` finds
a room for the size a player picks, and shares out an evening. A game with fewer places than the server
has `most` in `arenas.py`: `places.py` counts them. The characters of the lobby
and the shops are painted in `personnages.py`: skins, hats and tools go in the resource
pack, which must stay under 150 KB.

`groupes.py` writes `/party`, the groups that follow their leader, and `banniere.py` the banner of the
player list ([ADR 0071](../../docs/adr/0071-groupes-et-liste-des-joueurs.md)).

`titres.py` writes the titles before a name, which MineControl tells to the game
([ADR 0072](../../docs/adr/0072-titres-des-joueurs.md)). `fondateur.py` writes the menu of the founder, its
windows and its two commands ([ADR 0073](../../docs/adr/0073-menu-du-fondateur.md)).
`couronne.py` draws the crown of the title.

`profil.py` writes the profile of a player, the achievements and what they unlock. Their numbers are kept by the
worlds: add at the end ([ADR 0079](../../docs/adr/0079-profil-et-succes.md)). `parures.py` writes what only the
founder can wear, with the wings of `ailes.py` and the dragons and the crown of `sacre.py`
([ADR 0084](../../docs/adr/0084-parures-du-fondateur.md)).

`classement.py` writes the rankings of the lobby: MineControl tells them to the game, on
the boards and podiums drawn in `hub.py` and `pagoda.py`.

A new icon or item in `hud.py`, or a window of `fenetres.py` that changes, gives a new
resource pack: push it to `main` before players need it.

Raise `REVISION` in `build.py` with every change: MineControl then offers the
update to existing servers ([ADR 0054](../../docs/adr/0054-panneau-soiree.md)).
Raise `MAP` too when the drawn map changes, and set `COURSE` (or `WELLS_MAP`, for the
Dropper) to the same number
when the course itself changed: its best times then start again. Keep the published
resource packs: existing servers still point to them.
