# Changelog

All notable changes to MineControl are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and MineControl uses [Semantic Versioning](https://semver.org/)
([ADR 0041](docs/adr/0041-versions-et-releases.md)).

## [Unreleased]

### Added

- Minigames: the compass opens on a home that shows what matters now: the games that wait for players, first those that lack few. The
  players connected and where they are, your favourites and the last games you played are one click away. A left click joins a friend, a right click
  watches them. Each category has its page behind a tab that never moves, with the names of the games. The key F keeps a game among your
  favourites, which outlive a restart or an update. « Hasard » draws a game that the whole group can enter. « Retour » comes back to the
  last page in every window, and five Japanese guides with their showcases lead to the games on the square of the lobby. There is no
  limit left at 28 games or 6 maps. Existing servers get it with « Mettre à jour » once stopped; players download a new texture pack.
  See [ADR 0107](docs/adr/0107-des-menus-sans-limite.md).
- Minigames: new drawings for every window, in detailed Japanese pixel art: an illustrated banner for each game,
  worked frames, icons of their own, names that stand on one line. What answers to a click is exactly what is drawn. The home shows six games,
  those that wait for players first; your favourites (18 now) and your last games (12 now) have a page each. Your profile opens on a summary, with
  a page for each category. Achievements say what is locked, unlocked or worn and how far you are; rewards too. Without the texture
  pack every button shows an ordinary item that says what it does. The texture pack may now weigh up to 5 MB, and the game says so when
  it offers it. See [ADR 0108](docs/adr/0108-des-fenetres-en-morceaux.md).
- Minigames: in the compass, a left click now opens the window of the game, with its picture, its rules and who is waiting; Shift and a left click
  play at once. With several maps or team sizes, Shift joins the players who wait if there is only one place to go, else the window
  lets you choose. Leafing through the games wakes no map. The choice of a team shows how many chose each one. In the founder's menu, a click on a
  player opens their own window, and each confirmation names what will happen and to whom.
- Minigames: every game has an illustration that shows how it is played, in place of a few scenes shared in other colours: its banner, its
  picture, and an icon of its own. So do each map of Jump, Hide and Seek, Dropper and the boat race, each category, the profile, the
  achievements and the rewards.
- Minigames: all the achievements are seen at once, each with its picture, and three buttons keep all of them, those you have or those you
  lack. A click opens the page with their names. The profile tells the title you wear, the game you play most and how far your achievements are.
- Servers: a « Diagnostic » tab takes the place of « Graphiques » and keeps its charts. It says first whether the game keeps its pace,
  then shows the live TPS, how long ticks take (average, P95, P99), the memory of Java, the slowdowns of the last 30 days
  with what was going on, what is wrong with what to do about it, and every version installed. An advanced part, on demand, adds
  the chunks and the entities of each world, the pauses of the garbage collector, the arenas that are awake, asleep or waking,
  and how long the maps took to wake up. A measure that is not known says why, and is never shown as a zero. It can be set, or
  turned off, for each server. The live measures need a recent Paper and write nothing in the console. See
  [ADR 0104](docs/adr/0104-diagnostic-d-un-serveur.md).
- Minigames: the same tab holds the journal of the updates, checks the files, and puts the version before back.
- Minigames: « Mettre à jour » is all or nothing, even if the power goes in the middle. The new files are read back before and after
  they take the place of the older ones, and MineControl ends or undoes at its next start an update that was cut. A server
  never starts on half an update. Every update is kept in a journal, the version before can be put back, and the server can be backed
  up just before. The worlds, the rounds, the records, the profiles and the achievements are never touched. See
  [ADR 0103](docs/adr/0103-mises-a-jour-sures.md).
- Linux: when a new version does not answer, the installer puts the older one back with its database, and a power cut during the
  installation no longer leaves the machine without a program.
  It never touches the database while MineControl is still running: if it cannot be stopped, nothing is changed.
- Minigames: L'imposteur moves to a flying ship of fifteen rooms, furnished with 3D models. Sixteen tasks take the place of
  the ten of the palace, some of them in several rooms, with drawn windows, a wheel to hold, needles to stop and lanterns to
  shoot. Everybody chooses the colour of their kimono, reads their tasks at the right of the screen and holds a map. The
  impostor cuts the lights, jumbles the messages, closes the doors of a room or starts an alert that ends the game, and
  goes under the deck through golden screens. Mirrors watch the ship, a table counts who is where, votes stay secret until
  they are counted, and whoever is exiled walks the plank in front of all. Existing servers get it with « Mettre à jour » once
  stopped; players download a new texture pack of less than 3.5 MB. See
  [ADR 0098](docs/adr/0098-l-imposteur-sur-un-navire.md).
- Minigames: four new maps for the elytra race, chosen at its gate. An autumn canyon with its waterfalls and a nine-tailed
  fox, a neon city at night, a garden where everything is giant, around a bonsai one climbs in a spiral, and the Japanese underworld with
  a skeleton whose ribs one flies through. Each keeps its own records and has its own sky. Existing servers get them with
  « Mettre à jour » once stopped; players download a new texture pack. See [ADR 0097](docs/adr/0097-six-cartes-elytres.md).
- Minigames: five new tracks for the boat race, chosen at its gate. A snowy day around Mount Fuji with a frozen lake and
  an ice cave, a town lit for its festival, the crater of an oni whose mouth you drive through, a sea bed with the ribs of
  a whale and the palace of the dragon king, and a rainbow road among the stars, with nothing on its sides. Each keeps its own
  records, and races on different tracks can run at the same time. Existing servers get them with « Mettre à jour » once stopped;
  players download a new texture pack. See [ADR 0096](docs/adr/0096-six-pistes-de-bateau.md).
- Minigames: the general ranking now stands over the one of the evening on the great square of the lobby. It was only on
  a floor of the pagoda.
- Minigames: the records of the races tell who holds them, in the window of each map and in a new list of the « Soirée » tab. Those
  made before keep their player, and the lobby hears when one falls. See
  [ADR 0095](docs/adr/0095-records-et-classement-general.md).
- Minigames: a general ranking next to the one of the evening, with every round since the first. « Nouvelle soirée » only resets
  the evening.
- Minigames: play the same map again at once, with a click at the end of a game or `/rejouer`. When everybody wants to, the room
  empties after two seconds instead of eight, and a map that is about to open lets you in by itself instead of asking you to try
  again. Races now start after ten seconds. For a Dropper alone, the wait goes from 39 to about 15 seconds.
  See [ADR 0094](docs/adr/0094-rejouer-et-combat-ancien.md).
- Minigames: more of the fights of before 1.9 in every PvP game. A right click blocks with a sword, a jump while running gives a
  critical hit, and blows lost the sounds that came with 1.9. Aiming at somebody out of reach no longer
  blocks your clicks for half a second.
- Minigames: L'imposteur, for four to twelve players in a Japanese palace. Everybody has tasks to do, from a tea
  to carry to a melody to play again, but one player only pretends, and puts the others out one by one. The impostor sabotages the
  palace and uses secret passages; the others report a body or ring the bell, talk, then vote. Whoever is out keeps doing
  their tasks, unseen. With fewer than four players, the palace is open for a visit.
  See [ADR 0093](docs/adr/0093-l-imposteur.md).
- Minigames: Pictionary. One player draws a word on a canvas as wide as a theatre, by holding the button and looking where the line
  goes, with brushes, a bucket, a rubber and an undo. The others answer with `/d`; accents do not matter, and the game tells
  you when you are close. See [ADR 0091](docs/adr/0091-pictionary.md).
- Minigames: Téléphone dessiné, for three to eight players. Write a sentence, draw the one of somebody else, describe a
  drawing without its sentence, and so on. A theatre then tells every story step by step, and hearts go to the best
  moments. See [ADR 0092](docs/adr/0092-telephone-dessine.md).
- Minigames: Gun Game. Everybody for themselves in a quarter of smiths, with ten weapons, from an arquebus to a plain fan. Each
  player you bring down gives you the next weapon, being beaten hand to hand costs you one, and the first win with the fan ends
  the game. See [ADR 0088](docs/adr/0088-gun-game.md).
- Minigames: Bataille de peinture. Two teams paint a giant sheet of paper on the desk of a calligrapher, for three
  minutes. You run faster and fill your brush on your own colour, and drag your feet on the other. The share of each team is
  exact at any time. From 1v1 to 4v4. See [ADR 0089](docs/adr/0089-bataille-de-peinture.md).
- Minigames: Vol de bannière, a capture the flag between a fort in autumn and a fort under the snow. A bridge, a ridge, a
  forest and a tunnel lead from one to the other; the thief shines through the walls, and you only score while your own banner is
  at home. First team to three, from 1v1 to 4v4. See [ADR 0090](docs/adr/0090-vol-de-banniere.md).
- Minigames: an elytra race over two large maps. Fly two laps from ring to ring: golden rings push you
  where you look, blue ones lift you, and a missed ring only brings you back to the last one. The Valley goes through a
  gorge, a village on the water and cherry trees at sunset; the Dragon Sea goes under a giant wave, between ghost ships and up
  through a volcano, in a storm. It is played by one to twenty players and keeps the best times. The update of an existing
  server takes about a minute and a half more, once. See [ADR 0087](docs/adr/0087-course-en-elytres.md).
- Minigames: Block Party. Dance on the stage of a summer festival while the music plays; when it stops,
  run to the colour shown before the rest of the floor disappears. Each round is shorter, on one of 35 floors, and from
  the fifth one some have a trap. The last one standing wins, and one player alone can train. Existing servers get it with
  « Mettre à jour » once stopped; players download a new texture pack. See [ADR 0086](docs/adr/0086-block-party.md).
- Fallen Kingdom: the map is protected before the game. Until the launch, and after a stop, players are in adventure mode
  and can break or place nothing; only the game master keeps their mode. A box of the « Carte » tab turns it
  off. See [ADR 0078](docs/adr/0078-protection-hub-et-carte-fk.md).
- Minigames: a boat race on ice through a Japanese garden. Three laps over a lake, through a
  tunnel of torii, a temple hall, a crystal hill and a bamboo grove, each in a boat of their own that nothing breaks.
  A fall brings you back to the last gate, and the server keeps the best times. It is played by one to twenty
  players. Existing servers get it with « Mettre à jour » once stopped; players download a new
  texture pack. See [ADR 0080](docs/adr/0080-course-de-bateaux.md).
- Minigames: a profile for every player, with the item « Ton profil » of the lobby or `/profil`. It shows their games,
  wins and records in each game, and 28 achievements, which unlock titles, trails and victory effects. None of
  them helps to win. The rounds already kept by MineControl are counted. See
  [ADR 0079](docs/adr/0079-profil-et-succes.md).
- Minigames: three rewards for the founder of the server alone, put on or taken off with a click in their profile. A title in
  shining gold letters, the wings of a phoenix that beat when they run or fly, and a coronation after a win: two dragons coil
  around the winner while a giant crown comes down from the sky. The wings, the dragons and the crown are 3D models, and the
  wings are worn: they stay on the back at any speed. Other players do
  not see these rewards in their own profile. See [ADR 0084](docs/adr/0084-parures-du-fondateur.md).
- Minigames: Kamikakushi, a horror story played on the same side, sixteen games in all. The last night train stops among the
  trees and everybody has vanished but you. Search the
  train and hide from its inspector, follow a path that changes behind your back, give the crying dolls back to those they
  belong to while somebody counts, crawl through a burrow without a sound, then run. For one to eight players, no mod needed. It has
  its own sounds, many screams and sudden faces, and chat messages under a friend's name that the forest makes up for
  one player only. Existing servers get it with « Mettre à jour » once stopped; players download a new texture
  pack of less than 2.5 MB. See [ADR 0076](docs/adr/0076-kamikakushi.md).
- Kamikakushi: four more chapters, up to two endings. A village where every table is laid and nobody is there, the house of
  its doctor, which a group explores in two halves, a giant tree where the dark itself takes you, and the way back to
  the train. Each has its own puzzles, creature and sounds. Existing servers get them with « Mettre à jour » once
  stopped; players download a new texture pack of less than 2.5 MB. See
  [ADR 0081](docs/adr/0081-kamikakushi-la-suite.md).
- Kamikakushi: clues, papers, goals and dangers now show in the middle of the screen, one after the other, instead of only
  going by in the chat. A notebook next to the lamp keeps them all, and whoever joins late gets the pages already found.
  See [ADR 0083](docs/adr/0083-messages-de-kamikakushi.md).
- Discord: a server can write in one of your channels, through a webhook link you paste in its new « Discord » card.
  One message shows whether it is open, how many players are there and which games are on, edited in place without
  any notification. On a minigames server, the evening's ranking is posted once everybody has left for five minutes,
  or when you start a new evening. Off by default; the link is never shown again nor logged, and nothing on Discord
  can act on a server. See [ADR 0075](docs/adr/0075-discord-webhook.md).
- Minigames: Hanako, a horror game where everybody is on the same side, fifteen games in all. Locked at night in an old
  Japanese school, you look for talismans with a lamp that runs out, while the ghost of a schoolgirl listens to who runs.
  Hide in the lockers, free the friends she locked in the cellar, never lose sight of the dolls of the old wing, then run
  for the gate. It is made for one to eight players and needs no mod; it has screams and sudden faces. Existing
  servers get it with « Mettre à jour » once stopped; players download a new texture pack of less than 150 KB.
  See [ADR 0074](docs/adr/0074-hanako.md).
- Minigames: a menu for the founder, inside the game. The player with the « ♛ FONDATEUR » title gets an item in the
  lobby and in the waiting rooms, and the `/fondateur` command. They can send everybody to a game, call everybody back,
  start a game without waiting for the countdown (this one needs an operator), stop a single game, show an
  announcement on every screen with `/annonce`, and join a player or throw them out. Admins get nothing more.
  Existing servers get it with « Mettre à jour » once stopped; players download a new texture pack of
  less than 120 KB. See [ADR 0073](docs/adr/0073-menu-du-fondateur.md).
- Titles before a player's name. On a minigames server, the new « Titres » card of the evening tab
  chooses one « ♛ FONDATEUR » and up to ten « ✿ ADMIN ». The chat, the player list and the name above the head
  show them in the lobby and in the games without teams or secrets. In a Fallen Kingdom, the game master
  gets « ♛ MAÎTRE DU JEU » (« ♛ MAÎTRE » before Minecraft 1.13) while in no team, above the head and in the player list.
  On a minigames server, the crown is a drawing of the players' texture pack, with a cherry blossom.
  The admin title gives no permission. Existing minigames servers get them with « Mettre à jour » once stopped.
  See [ADR 0072](docs/adr/0072-titres-des-joueurs.md).
- Minigames: players can make their own groups with `/party`, or with the new item of the lobby. Invite
  someone with a click in the chat; when the leader enters a game, the whole group follows, in the same room and in
  the same team when it is large enough. No operator is needed. Existing servers get it with « Mettre à
  jour » once stopped; this time the update downloads a plugin, TAB, and players download a new texture
  pack of less than 120 KB. See [ADR 0071](docs/adr/0071-groupes-et-liste-des-joueurs.md).
- Minigames: more maps for three games. The Dropper gets five new levels of six wells each (Abysses,
  Festin, Forge, Cosmos, Manoir), the Jump two new courses (Falaise, Squelette) and Hide and Seek two new
  places to hide (Port, Maudit). Squelette and Maudit are dark, in the spirit of Japanese horror. The gate
  and the compass open a window to choose the map, with the record and your own best time on each; the
  chat tells the others which map somebody is waiting on. An evening draws one map for everybody. Existing
  servers get them with « Mettre à jour » once stopped; best times are kept. See
  [ADR 0069](docs/adr/0069-choix-de-la-carte.md).
- Minigames lobby: the rankings kept by MineControl are now shown in the game. On the square, a notice
  board lists the ten best players of the evening, next to a podium where the first three stand with
  their own skin. The second floor of the pagoda does the same for every round since the beginning.
  Both change at the end of each round and come back at each start; « Nouvelle soirée » only clears
  the square. Existing servers get them with « Mettre à jour » once stopped: the lobby is drawn
  again and best times are kept. See [ADR 0054](docs/adr/0054-panneau-soiree.md).
- Fallen Kingdom: a report of each game, in the new « Bilan » section. It shows the kills and deaths of every
  player while the game runs, then keeps them when it stops, whether you stop it from the
  application or in game. The plugin names no winner: choose the team, then announce the result
  in the chat with the best killer and the kills of each team. If the server stops during a game,
  its scores can still be kept. See [ADR 0068](docs/adr/0068-bilan-fallen-kingdom.md).
- Fallen Kingdom: « Hanami, les cinq jardins », a map drawn for MineControl, for
  Minecraft 1.8.8 and for 1.20 or later. An island in the shape of a cherry blossom, with
  a camp of 31 by 31 blocks on each of its five petals, wide natural caves on several storeys and
  a giant cherry tree in the middle, lit by garlands and lanterns, with a stair down to the End portal. Ores in the caves are within reach on foot, equal for
  every garden, and there is always a way back up without placing a block. By day, the trees let enough light
  through to keep monsters away. The caves also run under the camps, below 26 blocks of rock left for
  the chest rooms, so that a team can dig down to them. The Nether is a
  closed cavern of its own, with five blaze temples (about three blazes each at a time) and five gardens of nether wart, and each
  camp has a pen with cow and chicken spawners next to it. It comes first in **Carte** and
  is only installed when you ask; the maps of other authors are still offered. The border and the bases are already set, and **Événements**
  lists 48 places for lock chests: go there in one click and get a name for the chest.
  See [ADR 0067](docs/adr/0067-carte-fk-hanami.md).
- On Linux, servers can run on the Java of the system's packages when Adoptium is down.
  The Java page shows the command to install it; « Utiliser » then picks it. It stays where
  the system put it, so its updates keep coming. The Linux guide now sets up a Proxmox
  container, and keeps the virtual machine as another way. See
  [ADR 0066](docs/adr/0066-java-des-paquets-linux.md).
- MineControl runs on Linux (Debian, Ubuntu, 64-bit), for instance on a mini PC that stays
  on. `scripts\build-linux.cmd` makes a package that holds everything; its script installs
  MineControl as a service, started with the machine. It still listens on 127.0.0.1 only:
  open it through SSH the first time, then through Tailscale. The guide, in French, starts
  from an empty disk with Proxmox. See [docs/LINUX.md](docs/LINUX.md) and
  [ADR 0065](docs/adr/0065-linux.md).
- Minigames: The Towers, a new game true to the map of that name, fourteen games in all.
  Two bases stand over the void, and jumping into the pool at the back of the other one
  is a point; the first team with ten wins. There is no shop: take gear from the chests,
  then craft and enchant with the iron, lapis, gold and diamonds of three pagodas.
  Existing servers get all this with « Mettre à jour » once stopped: the lobby and arenas
  are drawn again, best times are kept, and players download a new texture pack of less
  than 120 KB. See [ADR 0064](docs/adr/0064-rush-towers-classiques.md).
- Minigames: the team games ask for the size of the teams, from 1v1 to 4v4, or
  1v1v1v1 to 4v4v4v4 in BedWars; Hikabrain stops at 3v3. Several games run at the same
  time, each in its own room: 2 for BedWars, 3 for Rush, Shiro and The Towers, 5 for
  Hikabrain. The chat invites the others to join, and an evening shares everybody out
  between the rooms. See [ADR 0063](docs/adr/0063-salles-et-tailles.md).
- Minigames: the shopkeepers and the characters of the lobby have their own Japanese
  clothes, hats and tools, and turn to whoever comes near.
- Minigames servers have team games with swords. In
  BedWars, up to four teams each defend a bed on their own island and set out to break
  the others. Rush is played by two teams, with TNT. In Shiro, you dive into
  the pool of the castle across the river; in Hikabrain, you cross a narrow path to
  touch the other bed. Choose your team in the waiting room, or let the draw do it.
  Swords hit without a pause, as before Minecraft 1.9; the rest of the fight is the one
  of today. Alone, or with friends in the same team, each game is a race against the
  clock with its own best times. Existing servers get them with « Mettre à jour » once
  stopped: the lobby and arenas are then drawn again, the best times of the Jump and
  the Dropper are kept, and players download a new texture pack of less than 100 KB.
  See [ADR 0062](docs/adr/0062-jeux-pvp.md).
- Minigames servers have two more games, nine in all. In the Dropper, alone or with
  others, you fall down six wells, from paper lanterns to a dragon: dodge everything
  and land in the water, or start the same well again. In Dé à coudre, from 2 players,
  everybody jumps in turn from a high board into a hot spring, and each jump turns
  one cell of water into a block; you are out at the first miss, but landing in a hole
  of a single block gives a spare life. In the lobby, click the old well or the small bath, or use the
  compass. Existing servers get them with « Mettre à jour » once stopped; the best
  times of the Jump are kept, and players download a new texture pack of a few KB.
  See [ADR 0061](docs/adr/0061-dropper-de-a-coudre.md).
- Minigames servers have a seventh game, Build Battle, from 3 players.
  Everybody builds the same random theme for 5 minutes in creative mode, hidden in
  their own Japanese room, then all are taken from room to room to discover the
  buildings and give a mark; the builder's name is only shown after the vote. With fewer players, it is a free
  workshop. Existing servers get it with « Mettre à jour » once stopped; the best
  times of the Jump are kept, and players have no new texture pack to download.
  See [ADR 0060](docs/adr/0060-build-battle.md).
- Minigames servers have a sixth game, Loup-garou (Werewolf), in a Japanese hamlet
  around a fire, from 6 players. Seven secret roles, nights with a black screen for
  those who sleep, a chat for the wolves (`/loup`), then a debate and a vote. The
  sky really goes from night to day. With fewer players, the hamlet is free to
  visit. Existing servers get it with « Mettre à jour » once stopped; the best times
  of the Jump are kept, and players download a new texture pack of a few KB.
  See [ADR 0059](docs/adr/0059-loup-garou.md).
- Minigames servers have a fifth game, Murder, in a Japanese inn at night, from
  4 players. One murderer with a knife, one detective with a bow, and everyone only
  sees their own role. Ten gold ingots give an innocent a bow with one arrow, and
  whoever kills an innocent dies too. The bow shoots at the first click, then needs
  5 seconds. With fewer players, the inn and its secret passages are free to visit.
  Existing servers get it with « Mettre à jour » once stopped; the best times of the
  Jump are kept. See [ADR 0058](docs/adr/0058-murder.md).
- MineControl has a new look, Hanami: a Japanese garden at night, like the
  minigames lobby. It is now the default theme; Crépuscule, Boréal and
  Obsidienne stay one click away in the settings. On the dashboard, each server
  has a paper lantern, lit while it runs. If you had picked Crépuscule yourself,
  pick it again once. See [ADR 0057](docs/adr/0057-theme-hanami.md).
- New logo, a lit paper lantern with a cherry blossom and the pixel « M », in the
  app, the browser tab and the Windows icons.
- Minigames: players who are out of TNT Run or Spleef now watch as spectators,
  free to fly around the arena, and can leave before the end by holding sneak and
  jump for a second. In the Jump, the others have one minute left once 30% of the
  players are at the top. In Hide and Seek, hidden players get a bell to make one
  of nine sounds; those who stay silent still meow now and then. Existing servers
  get this with « Mettre à jour » once stopped, and their map is not drawn again.
- Minigames servers have a fourth game, Hide and Seek, in a Japanese village at
  dusk. Players choose one of 18 objects and become a real block when they stay
  still, while the seekers search with a lantern. Found players and latecomers
  join the seekers, and hidden players meow now and then. Existing servers get it
  with « Mettre à jour » once stopped; the best times of the Jump are kept.
  See [ADR 0056](docs/adr/0056-hide-and-seek.md).
- Minigames servers have a third game, the Jump: a timed climb around a mountain
  up to a pagoda, playable alone or in a race. Falling brings the player back to
  the last of six stages, and nobody can fly there. The server keeps everyone's best time and shows the
  record at the start. Existing servers get it with « Mettre à jour » once stopped;
  the lobby and arenas are then drawn again at the next start.
  See [ADR 0055](docs/adr/0055-jump.md).
- « Soirée » tab on minigames servers: send everyone to the next game, call
  everyone back to the lobby, follow who plays or watches, and keep the evening's
  scores, which can be shown in the chat (migration `0027`). Servers created
  earlier get the new files with « Mettre à jour » once stopped.
  See [ADR 0054](docs/adr/0054-panneau-soiree.md).
- Server creation has two tabs, « Survie » and « Mini-jeux ». The second one
  creates a minigames server on Paper 26.1.2: a lobby named Hanami with portals, TNT Run
  and Spleef. The plugins come from Modrinth, and the lobby and arenas are drawn at
  the first start. Players download a small resource pack from this repository
  (migration `0026`). See [ADR 0053](docs/adr/0053-mini-jeux.md).
- Launching a Fallen Kingdom game first loads the terrain around each base,
  a few chunks at a time, so the server does not load every base at once when
  the plugin teleports the players. The progress is shown, « Lancer sans
  attendre » skips it and the areas are released one minute after the start.
  Missing terrain can be generated beforehand (Minecraft 1.13.1 or later,
  migration `0025`). See [ADR 0052](docs/adr/0052-chargement-bases-fk.md).
- Fallen Kingdom on Minecraft 1.8.8: the missing terrain around the bases is
  generated before the game starts. Base walls accept the old block names and
  their variants, such as `stained_clay:14`, with suggestions for the version.
- Change a running server's difficulty from its configuration: it applies in
  game at once and is kept for the next start.
- Follow connected players from the Fallen Kingdom map, filter them by team
  and teleport the game master to a player. Position queries are optional,
  require Minecraft 1.16 or later and print coordinates to the server log.
  The in-game panel also opens lock chests and sends announcements.
- Configure Fallen Kingdom after server creation. Select a match format,
  install supported maps or import a ZIP, create named teams, swap detected
  bases, adjust their radius and assign whitelisted players.
- Keep a clean copy of imported terrain and restore local FK settings with
  new server backups. See [ADR 0050](docs/adr/0050-organisation-fk.md).
- Fallen Kingdom lock chests appear on the map and in a list read from the
  plugin save. Teleport the game master to a chest, open its 27 slots and
  add items from a searchable picker with names and icons taken from the
  Minecraft client installed on this PC (Minecraft 1.17 or later).
- The rules panel shows every value saved by the plugin instead of
  « Plugin », adds the vertical limit and lists the other plugin settings.

- Fallen Kingdom now reads Java region files to display a zoomable terrain
  map for bases and timed chests. Review detected square platforms, save
  their centres and radii together and guide the host from one base to
  the next with one in-game confirmation per team.
- Fallen Kingdom creation now matches two to ten teams to map authors’
  pages. Assign players manually or draw balanced teams, reserve a host
  slot and keep a custom border and base capacity per world (migration
  `0023`). Import the terrain before starting a suggested map.
- Game masters can send announcements, opt into calendar reminders and set
  up a scoreboard from clickable links.
- Fallen Kingdom now has five sections for teams, maps and bases, rules,
  in-game tools and events. Paste the roster, import a Java map, place bases on
  a plan and save layouts per world and team count (migration `0022`).
  Prepare a group announcement and send private clickable FK actions to
  the game master for chest rooms, inventory and scoreboard editing.

- The Worlds tab lists a server's Java worlds and their standard dimensions.
  Import terrain from a ZIP or duplicate a local world with its player files
  and datapacks. Both actions create a separate folder. Select a world for
  the next start with confirmation while the server is stopped.

- Server library with illustrated cards, a compact list, favorites, categories,
  search, filters and sorting. Pick a built-in landscape or a local picture.
  The dashboard can reopen the last server viewed or start an eligible server
  on request. Privacy settings let you pause visits or clear local choices.

- Application settings for four illustrated themes, eight accent colors,
  interface size and density, a collapsible menu and reduced motion.
  Customize dashboard sections and console readability, or hide the public
  game address and storage path when sharing the screen. Preferences stay
  in the current browser profile.

- **Fallen Kingdom**: a third way to create a server. Paper with the
  FallenKingdom plugin from Modrinth, three combat choices (recent, recent
  with the 1.8 combat for everyone through OldCombatMechanics, or 1.8.8),
  and a map sized for the expected players. A "Fallen Kingdom" tab lets the
  game master split the players into teams, set the rules, send the set-up
  to the plugin, set each base with a link in the game chat, start, pause
  and stop the game, follow its state and day, and replay on the same map.

- Map-only ZIP export for sharing terrain. Full transfers retain Fallen
  Kingdom teams, rules and the pre-game backup reference.
- An isolated default profile for browser and desktop previews. The dashboard
  identifies test profiles and flags recovery folders awaiting manual review.

### Changed

- Minigames: at rest, the server only keeps the lobby loaded. A map wakes up when somebody asks for it, in less than a second
  most of the time, and goes back to sleep after a minute without a game, a player, nor a spectator. Without players, what
  the server holds in memory goes from 1.2 GB to 0.5 GB, its processor time is about halved, and new maps cost nothing until they
  are played. Nothing to download, and « Mettre à jour » cleans existing servers at their next start. See
  [ADR 0099](docs/adr/0099-cartes-endormies.md).
- Minigames: the work of the server no longer grows with the games and the maps. Only the arenas somebody plays in are looked after,
  each at its own moment of the second instead of all at once, and the lobby rests when nobody is there. What the rooms and the
  maps of a game have in common is written once, which takes 15,000 commands out of the memory of the server. No rule, map nor
  effect changes, and there is nothing to download. See [ADR 0100](docs/adr/0100-travail-des-arenes.md).
- Minigames: a server can now have 999 arenas instead of 99, to go towards fifty games and hundreds of maps. The maps of a game share
  what they have in common, which takes 8,000 more commands out of the memory of the server. Nothing changes for the players. See
  [ADR 0101](docs/adr/0101-des-arenes-par-centaines.md).
- Minigames: the « Soirée » tab stays fast whatever the number of rounds played. It read all of them again every two seconds: with ten
  thousand rounds, a refresh goes from 253 to 5 ms, and from 3.6 seconds to 46 ms when eight people look at once. The rankings of
  the lobby follow the end of a round as quickly. No result, record, profile nor achievement changes. See
  [ADR 0102](docs/adr/0102-des-classements-qui-suivent-les-manches.md).
- Minigames: no left hand in the PvP games, as before 1.9. A right click blocks with a sword, so the blocks held there could not
  be placed any more. Whatever comes in it goes back to the inventory.
- Minigames: the canvas of Pictionary and Téléphone dessiné is more than five times larger, 96 by 56 blocks instead of 40 by 24, with
  finer brushes. The theatre and the eight workshops grew with it.
- Minigames: the Dragon Sea of the elytra race is full of life: villages on stilts, shrines, ruins, hundreds of lanterns, stone arches,
  waterfalls, a sea serpent and a wall of storm around it.
- Minigames: the compass is easier to read. The games of every family start in the same column, and a small board tells what each
  click does.
- Minigames: the titles under the names disappear while players fight, everywhere on the server, and come back afterwards.
- Minigames: the lobby is now one great square. You arrive in the middle, and every game stands around you, facing the center, with a side
  for each family: PvP, mystery, races, last one standing and building. Nothing hides a gate, a click on a family in the compass
  takes you to its side, and eleven places are already drawn for the next games. The pagoda, the tea house, a sand garden and
  the crystal pool are in the corners, behind a river. Existing servers get it with « Mettre à jour » once stopped. See
  [ADR 0085](docs/adr/0085-grande-place-du-hub.md).
- Minigames: the creatures of Hanako and Kamikakushi no longer have the shape of a player. They are sculpted and
  animated for these games, and still need no mod. See [ADR 0077](docs/adr/0077-creatures-et-enigmes.md).
- Kamikakushi: six puzzles to solve together, with another solution at every game: a lock, an electric panel, stone
  guardians, bells, the names of the missing, and two hearts to hold at once. One runs for five seconds in a row, except
  when hunted. A group that stays stuck hears a hint after two minutes, a better one after four, and the answer
  after six. Existing servers get all this with « Mettre à jour » once stopped.
- Minigames: in BedWars, Rush and Shiro, the forge of a base has as many piles of iron and gold as a full team has players, instead of a
  single one to share: one in 1v1, two in 2v2, four in 4v4. Every base gives as much, even to a player alone in their
  team, and a golden stone marks each place. In The Towers, the chests and the pagodas give twice as much from three
  players per team, and three times as much from five.
- Minigames: Hanako and Kamikakushi take eight players at most, instead of twenty. Whoever comes too many watches, and
  plays first the next time the evening sends everybody there. Existing servers get all this with « Mettre à jour » once
  stopped; players download a new texture pack of less than 2.5 MB.
- Minigames: « Mettre à jour » now installs a plugin that the server was created without, checked like the others.
- Minigames servers use half the memory: about 0.8 GB really in use after a start, instead of 1.5 with the
  new maps drawn the old way. The maps are now read from files when they are laid, instead of staying in
  memory as commands, and laying them takes half the time. After an update, restart the server once more
  to free the memory used by the drawing. See [ADR 0070](docs/adr/0070-cartes-en-structures.md).
- Minigames: Rush and Hikabrain now follow the rules players know. In Rush, only TNT
  destroys a bed: place it, then light it with a flint and steel. Four shopkeepers sell
  blocks, TNT, potions and weapons, diamonds fall on two islets, and a death takes
  everything you bought. In Hikabrain, the path is a straight line one block wide.
- Minigames: the game between two castles is now called Shiro, with the same rules and
  best times.
- Minigames: a block placed where building is not allowed (beds, spawns, shops, forges,
  height limit) disappears at once, and you get it back.
- Minigames: the compass of the lobby shows the games by category, in a window drawn
  like the rest of the lobby, with the players of each one. A left click joins, a right
  click watches. `/jeux` opens it too, and `/hub` goes back to the lobby. The creation
  page and the « Soirée » tab use the same categories.
- Minigames, after the first games with players:
  - Spleef: a right click with the shovel throws a snowball, one every second, that
    breaks the block it touches. Hiding in a corner no longer protects anybody.
  - Hide and Seek: the seekers hear every sound of the hidden players from anywhere in
    the village, and can tell its direction.
  - Dropper: a miss is now announced (« Raté ! ») with the number of the well that
    starts again, each new well shows its name, and landing on the edge of the pool with
    one foot in the water counts.
- Minigames: the list of games takes less room. The top of the lobby's screen only
  names the games somebody plays, and the creation page shows one line for each
  game, with its rules one click away.
- The README is a walk through a Hanami evening: the name on eleven lanterns, the
  features as festival stalls and the minigames. It opens in French, with the
  English page one click away (`README.en.md`), and says what is not in the 1.0.0
  download yet.
- « En cours d'exécution » and « En direct » are green in every theme, and
  checkboxes take the colors of the theme.
- Export and delete actions are in the server library's **…** menu. Deleting
  a server still requires typing its name.

- Each server page groups controls in a single themed header and gives
  the tabs the full page width. Stopped servers show their configuration
  and keep past measurements under Charts. On phones, tap live readings
  to expand them. The console supports fullscreen where available.

- The dashboard puts servers and recent events first. Pages and secondary
  tabs load on demand. Process memory and the Java heap limit are labelled
  separately.
- Opening a game port without a whitelist requires explicit permission.
  A failed port closure is reported and retried. Database migration 0021
  gives existing servers no permission to bypass this check.
- Remote console streams close on sign-out, expiry, password changes and
  when remote access is disabled.
- The Fallen Kingdom map never saves the world by itself. While the server
  runs, « Enregistrer le monde » writes recent changes on request, then
  « Relire la carte » shows them.
- The Fallen Kingdom game master may also play in a team when added by hand.
  The random split still leaves them out.

### Fixed

- Minigames: a group enters a game with few places (the Impostor, Hanako...) whole or not at all, and its places are kept at the same
  moment. Chance counts who waits there already. Evenings led by the founder still share everybody out one by one.
- Minigames: after a game of Hide and Seek or Hanako, two players could carry the same number, and an invitation to a group or the
  « Joueurs » window of the founder could reach the wrong one. Each player now has a number that no game writes.
- Minigames: the impostor, after the first real games
  ([ADR 0098](docs/adr/0098-l-imposteur-sur-un-navire.md)):
  - Furniture no longer stands inside the walls of the ship, and the map is no longer built if a piece of it goes back there.
  - The pictures of the small windows are back: lanterns, threads, vials, seals and others showed plain sheets of paper.
  - Each small window now says what to do, in its title and when the mouse is over a picture.
  - The task list of a colour was on the screen of players who were not in the game. It now only shows while a game runs.
- Minigames: a series of rare endings, found by robots that now play all 25 games on a test server
  ([ADR 0105](docs/adr/0105-des-robots-pour-les-mini-jeux.md)):
  - Hanako and Kamikakushi: once everybody had given up, the next players were sent back to the hub a few seconds after they
    came in.
  - The Towers, Shiro and Hikabrain: when both teams scored their last point at the same instant, the first team always won. The
    next point now decides.
  - BedWars and Rush: nobody wins when the last two players go out together, instead of one of them.
  - Races: two players with the same time now share the same place.
  - Murder: the game never ended when the killer and the last innocent died together.
  - Pictionary: nobody wins when not a single word was found, instead of everybody.
  - Spleef and TNT Run no longer look open while their floors are still being restored.
  - `/hub` after `/rejouer` no longer brings a player back into the arena.
  - After a crash of the server in the middle of a game, a player back in the lobby no longer counts as being in the arena.
  - Hanako: leaving and coming back no longer wipes out a capture. A player held in the cell went free that way, and one who
    was out of the game played again.
  - Elytra race: with a slow connection (from about 60 ms), a player brought back to a ring was brought back again at each
    instant, and could not open their wings any more.
- Minigames: whoever came to watch Pictionary or Téléphone dessiné stayed at the entrance, behind a wall. They now fly, as in the
  other games.
- Minigames: a server that was not updated yet no longer gives the points of a round to another game. MineControl now reads
  the numbers of the arenas from the files of the server, whatever their version. If they cannot be read, or if one is missing, the
  rounds give no points until they can, and the « Soirée » tab says so. See
  [ADR 0099](docs/adr/0099-cartes-endormies.md).
- Minigames: a player could be sent back to the hub in the middle of a game. One notch of the wheel too far while holding the right
  button started the way out, which went on once the weapon was back in hand. Putting the item away now cancels it, in every game.
- Minigames: Bataille de peinture is much quieter. A brush is heard twice a second at most, softly, and filling it makes no sound.
  See [ADR 0089](docs/adr/0089-bataille-de-peinture.md).
- An empty server kept all the memory its start had needed, up to its maximum. With the « Optimisées » Java options, it now gives back
  what it does not use, without going below its minimum memory. A minigames server set from 2 to 4 GB goes from 4.3 to 2.5 GB with
  nobody online. Needs Java 12 or later. See [ADR 0021](docs/adr/0021-diagnostic-et-performances.md).
- Minigames: the winds of the elytra race now carry you up to the next ring, wherever you look. The one in the shaft was too weak, and the
  blue rings of the Dragon Sea threw you far too high.
- Minigames: after an elytra race, spectators were stuck in the waiting room.
- Minigames: blocks placed with very fast clicks went missing, because Paper dropped the clicks beyond nine in 0.3 seconds. That
  limit is now off on minigames servers; existing ones get it with « Mettre à jour » once stopped.
- Minigames: a server with the default 2 GB of memory could run short of it while it drew the maps, and leave one of them empty
  without a word. The maps are now laid in small pieces that the game forgets at once. If one is missing, the console says so and
  the server draws everything again at its next start. See [ADR 0070](docs/adr/0070-cartes-en-structures.md).
- Minigames: an operator who watched a game fell out of the map. They now stay in the air like everybody else.
- Minigames: players who only watch a game are no longer counted among its players.
- Minigames: an operator could hit the players in the lobby, and kill its characters in creative mode. Nobody can any more.
  Existing servers get it with « Mettre à jour » once stopped. See [ADR 0078](docs/adr/0078-protection-hub-et-carte-fk.md).
- Kamikakushi: in the glade, the one who counts stayed for ever when nobody moved. She now comes closer, then leaves.
- Minigames: the start of a race no longer wipes the arrivals of another race being played (Jump, Dropper).
- Minigames: in Hanako and Kamikakushi, one saw the characters fall and die each time they moved elsewhere. They now
  go away without a trace. Existing servers get it with « Mettre à jour » once stopped.
- Minigames: when an update redraws the lobby, no piece of the former trees and bushes stays behind any more.
- Minigames lobby: operators could neither double jump nor fly without typing `/fly` each time. They now fly in the lobby
  as soon as they arrive or come back from a game, and never inside a game. Existing servers get it with « Mettre à
  jour » once stopped; the texture pack does not change.
- Minigames lobby: an operator in creative mode could break, place and use its blocks by accident. The lobby is now
  protected from everybody. « Mettre à jour » also draws the map again, which repairs what was broken.
- Hanako: a player out of breath who keeps running no longer pants five times a second, but every two seconds.
- Hanako: the sun no longer shows, as a big yellow square, through the windows at the end of the corridors.
- Minigames: the player list (Tab key) no longer mixes with the bars at the top of the screen: a banner
  hides them while the key is held. It also keeps its look in every game, instead of only in the lobby.
- Minigames: a landing of the Jump counts from rim to rim. Cutting across its inner edge missed the stage,
  then the summit did not count as an arrival.
- Fallen Kingdom: a launch is confirmed at once. It could stay « Lancement envoyé » for up to five
  minutes. A game started or stopped by a command typed in game is followed too.
- Fallen Kingdom: after a stopped game, the application advises to restart the server before the
  next one. Until then the plugin no longer saves anything, and a crash would bring the old game back.
- Fallen Kingdom: « Rejouer sur la même carte » no longer resumes an older game. It did when a game had
  been stopped and the next one launched without restarting the server.
- « database is locked » no longer appears when two tasks save at the same moment, for
  instance a backup while a server stops.
- Minigames: an update no longer tells the death of each character of the lobby in the console.
- Minigames: a player who touched the ceiling of a Build Battle room could not come down
  again.
- Minigames, Spleef: every right click throws a snowball, without a pause between two.
- Minigames, The Towers: no bridge joins the bases and the pagodas any more. Players build
  theirs, and come back with 32 blocks of glass instead of 15.
- Minigames, Hikabrain: a wall closes each side of the way, and the bridge is now a full wall of
  sandstone down to the void: nobody passes under it.
- Minigames, in the five team games: blows push back as hard as in Minecraft 1.8 and lift a
  player hit in the air; swords and axes forgive a click that nearly misses.
- Minigames: the player list (Tab) tells who is in the lobby, waiting for a game, playing
  or watching. Existing servers get all these changes with « Mettre à jour » once stopped;
  the texture pack does not change.
- A server with a long welcome message (more than 150 characters, colours included) can be
  exported again.
- The export panel of a server is readable again: it no longer lets the banner show
  through its text.
- Minigames: the pagodas of The Towers can be crossed on foot. Their two lower floors
  had doors one block high, and nobody could climb a ramp to the top. Existing servers
  get it with « Mettre à jour » once stopped; the texture pack does not change.
- Minigames lobby: the gates of Hide and Seek, TNT Run and the Jump are whole again.
  Each gate cut a corner of its neighbour, and a cherry branch grew through TNT Run.
  Existing servers get this with « Mettre à jour » once stopped; the lobby and arenas
  are then drawn again, and the best times of the Jump are kept.
- Loup-garou: the messages of `/loup` are no longer shown between quotation marks.
- The browser tab takes a new MineControl logo at once. Firefox kept the previous
  one until Ctrl+F5, because the icon kept the same address.
- Going straight from one server's page to another in the browser history no
  longer leaves the name and buttons of the first one on screen.
- A server stopped right after its launch could stay on « Arrêt… » for ever,
  because Paper loses a stop order read on its first tick. The order is now
  sent again until the server exits.
- « Centrer » puts coloured welcome messages in the middle: it counted the
  colour codes as visible letters. Japanese characters and common symbols now
  have their real width in the preview.
- The Fallen Kingdom scoreboard model replaces the whole board in one click,
  without chat links. Its lines were sent upside down below the old ones and
  one was too long for Minecraft 1.8.8. Line numbers now match those shown in
  game, and « Remettre le tableau du plugin » restores the default board.
- Saving a running Paper 1.8.8 server no longer freezes it until it crashes:
  its `save-all flush` command never ends. Backups, « Enregistrer le monde »
  and the launch of a Fallen Kingdom game now use `save-all` on Paper before
  1.13 and wait for the files to settle.
- A rule typed in game is kept only when the plugin answers for that rule:
  an unrelated plugin message no longer counts as a confirmation.
- A lock chest removed then made again elsewhere with the same name shows
  once, at its new place, before the plugin saves.
- Fallen Kingdom changes made in game reach the app without waiting for the
  plugin's 5-minute save: a rule typed with `/fk rules` and accepted by the
  plugin updates the app's value and a new lock chest is listed at once.
- A Fallen Kingdom game can be paused right after « Lancer »: the plugin says
  nothing on start and saves only every 5 minutes, so its answer to the pause
  now sets the state.
- The Fallen Kingdom map reads a widely explored world again: half generated
  chunks at its edges skip their empty sections, which made the read about
  three times faster on a real world.
- « Arrêter la partie » stops a Fallen Kingdom game in one click: the plugin
  asks to type its stop command twice. An unconfirmed stop no longer locks the
  game controls for good.
- A lock chest removed in game with `/fk chests remove` leaves the map, the
  list and the item editor at once instead of after the plugin's next save.
- Verify all 27 slots after a lock chest edit. Report incomplete writes and
  unknown lock states, reject old edits after a restart and center chest
  teleports correctly at negative coordinates.
- Preserve the cursor when typing immediately after applying a message style.
- Fallen Kingdom no longer stops at « Plan non enregistré » when the world
  or the teams changed since the terrain analysis: it runs the analysis again
  and asks to check the bases before using them.
- Connected players are counted again on servers before Minecraft 1.21.9
  running plugins that hide join messages, such as FallenKingdom. The game
  master is no longer reported offline while in game.
- Automatic backups now report completion after pruning older copies, so
  the first refresh already reflects the retention limit.

- Fallen Kingdom separates commands from plugin confirmations. Pause and
  resume follow the observed phase. An offline server shows history only.
  A restart during the pre-game backup cancels the launch.

- Server totals remain visible when all servers are stopped. The dashboard
  distinguishes missing measurements from actual zeroes.

- The friends card refreshes after whitelist changes and warns when the
  active list is empty. If the server requires a whitelist while opening
  the port, the app asks for explicit public consent before retrying.

- A locked cache file on Windows no longer prevents the Java catalogue from
  displaying a successful download. The previous offline copy survives
  if the file stays locked.

- A failed folder scan or missing configuration prevents a backup from
  being marked complete. A restart rolls back an interrupted restore.
- New backups omit the generated management secret. When Windows cannot
  identify the management listener, player counts fall back to the console.
- Export and Fallen Kingdom launch follow their own backup jobs. If another
  backup replaces the job, the operation fails safely.


- **Backups**: live backups of Minecraft 26.x servers were never confirmed
  ("save_not_confirmed"), because 26.x writes "System chat: Saved the game".

## [1.0.0] - 2026-12-10

First public release.

### Added

- **Servers**: Vanilla, Paper, Fabric, NeoForge and Forge servers for every
  Minecraft version their makers support, downloaded from official sources
  and checked against published checksums; creation wizard; start, graceful
  stop, restart, confirmed force stop; orphan servers picked up again.
- **Java**: detection of installed runtimes and one-click Temurin installs
  from Adoptium, verified, with the right Java chosen for each version.
- **Console**: live, coloured output with search, and commands with history.
- **Monitoring**: CPU, memory, players and uptime per server, last hour in
  charts, totals on the dashboard; crash diagnosis and on-demand TPS.
- **Players**: whitelist, operators, player and IP bans, kicks; player
  statistics with records, rankings and history.
- **Backups**: manual or scheduled, running server included; download and
  verified restore.
- **Configuration and files**: checked `server.properties` settings and a
  file manager restricted to the server's folder.
- **Plugins, mods, modpacks and datapacks**: Modrinth and Hangar plugins for
  Paper, Modrinth mods for Fabric, NeoForge and Forge, Modrinth modpacks
  (catalogue or `.mrpack`), datapacks; installs verified by checksum, updates
  offered, dependencies flagged; mod packs prepared for players.
- **Reliability**: restart after a crash, daily restart with an in-game
  countdown, start with MineControl.
- **Performance**: optimised server out of the box (performance mods,
  tuned Java options) and world pre-generation while nobody plays.
- **Server identity**: server icon cropped in the app and a two-line coloured
  MOTD with a live preview of Minecraft's multiplayer list.
- **Friends**: port opened on the router by UPnP while the server runs and
  an address to share; export and import of a server to move it to another PC.
- **Windows app**: installer, its own window, tray icon, optional start with
  Windows; data kept in `%LOCALAPPDATA%\MineControl`.
- **Remote access**: from a phone or another PC through a private Tailscale
  network, password protected and off by default.

[1.0.0]: https://github.com/Lenular91/MineControl/releases/tag/v1.0.0
