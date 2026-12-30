<p id="top" align="center">
<a href="https://github.com/Lenular91/MineControl/releases/latest"><img src="docs/readme/en/banner.svg" width="100%" alt="MineControl. Create, run and watch over your Minecraft servers from one clean app on Windows."></a>
</p>

<p align="center">
<a href="https://github.com/Lenular91/MineControl/releases/latest"><img src="docs/readme/en/button-download.svg" alt="Download for Windows"></a>
<a href="README.md"><img src="docs/readme/en/button-language.svg" alt="Lire en français"></a>
</p>

<p align="center">
<a href="https://github.com/Lenular91/MineControl/actions/workflows/ci.yml"><img src="https://github.com/Lenular91/MineControl/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<a href="https://github.com/Lenular91/MineControl/releases/latest"><img src="https://img.shields.io/badge/release-v1.0.0-d8427f" alt="Release v1.0.0"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-d8427f" alt="License: MIT"></a>
<a href="#install"><img src="https://img.shields.io/badge/Windows-11-7f5789" alt="Windows 11"></a>
</p>

<p align="center">
<a href="#features">技&nbsp;Features</a> &ensp;
<a href="#install">入&nbsp;Install</a> &ensp;
<a href="#your-first-server">始&nbsp;First&nbsp;server</a> &ensp;
<a href="#minigames-evening">遊&nbsp;Minigames</a> &ensp;
<a href="#make-it-yours">彩&nbsp;Themes</a> &ensp;
<a href="#security">守&nbsp;Security</a> &ensp;
<a href="#build-from-source">作&nbsp;Source</a> &ensp;
<a href="#documentation">書&nbsp;Docs</a>
</p>

MineControl runs on your PC and gives you a single place to host Minecraft Java
servers for you and your friends. Pick a version and click create: MineControl
downloads the server from its official source, checks it, finds the right Java
and starts it. Then follow it live, manage players, back it up, add mods and
share it with friends. No command line, no port forwarding guides.

The app itself is in French.

<img src="docs/images/dashboard.png" width="100%" alt="MineControl's dashboard: the servers, their lanterns and the latest events">

<p id="features"><a href="#features"><img src="docs/readme/en/title-features.svg" width="100%" alt="Features"></a></p>

<p align="center">
<a href="#everything"><img src="docs/readme/en/stall-servers.svg" width="408" alt="Every server: Vanilla, Paper, Fabric, NeoForge and Forge, from official sources, with the right Java."></a>
<a href="#everything"><img src="docs/readme/en/stall-live.svg" width="408" alt="Live: Console, players, memory and TPS as they happen, and the reason for a crash."></a>
<a href="#everything"><img src="docs/readme/en/stall-worlds.svg" width="408" alt="Worlds and backups: Import a map, back it up even while you play, and restore it with every file checked."></a>
<a href="#everything"><img src="docs/readme/en/stall-mods.svg" width="408" alt="Mods and plugins: Modrinth and Hangar in the app, updates offered, and a pack ready for your players."></a>
<a href="#everything"><img src="docs/readme/en/stall-friends.svg" width="408" alt="With friends: Open your server to a whitelist, and look after it from your phone, on a private network."></a>
<a href="#everything"><img src="docs/readme/en/stall-evenings.svg" width="408" alt="Game evenings: Lead a Fallen Kingdom game, or open a lobby of minigames that keeps the scores."></a>
</p>

<details id="everything">
<summary><b>Everything MineControl does, line by line</b></summary>
<br>

| Feature | What it does |
|---|---|
| **Every server type** | Vanilla, Paper, Fabric, NeoForge and Forge, for every Minecraft version they support. Releases, snapshots and old versions are told apart. |
| **Verified downloads** | Official sources only, checked against published checksums. The right Java (Temurin) is installed in one click. |
| **Live console** | Coloured output, search, commands with history. |
| **Monitoring** | CPU, memory, players, uptime and TPS per server, charts of the last hour, crash diagnosis. |
| **Players** | Whitelist, operators, bans, kicks, and player statistics with records and rankings. |
| **Worlds** | Import a Java map ZIP, duplicate a local world and choose which one loads on the next start. |
| **Backups** | Manual or scheduled, even while the server runs; verified restore. |
| **Plugins, mods, modpacks, datapacks** | Modrinth and Hangar catalogues, Modrinth modpacks, updates offered, mod packs ready to give to players. |
| **Optimised by default** | Performance mods and tuned Java options from the start; the world is pre-generated while nobody plays. |
| **Fallen Kingdom** | Split players into teams, play on the five-camp Hanami map or import your own, place bases on an interactive plan, customize the rules and scoreboard, follow the game, keep its report (kills, deaths, winning team) and replay on the same map. |
| **Minigames** | A server ready to play for your evenings with friends: a Japanese-style lobby, twenty-five games sorted by category and scores kept by MineControl. |
| **Discord** | In the channel you choose: a message that tells whether the server is open, and the results of the evening. |
| **Server identity** | Your own server icon and a two-line coloured message, with a live preview of Minecraft's server list. |
| **Themes** | Hanami, cherry trees lit by lanterns at night, or one of three other scenes, with eight accent colors. |
| **Play with friends** | Enable the whitelist before opening an Internet port via UPnP. Public access without a whitelist requires explicit consent. |
| **Transfer and sharing** | Private transfers include backups and Fallen Kingdom settings. The map-only ZIP contains standard dimensions. |
| **Reliability** | Restart after a crash, daily restart with an in-game countdown, start with MineControl. |
| **Remote access** | Manage your servers from your phone through a private Tailscale network, password protected and off by default. |

</details>

Each server has its own page, with its console and its measures live:

<img src="docs/images/server.png" width="100%" alt="A server's page: live console and measures">

<p id="install"><a href="#install"><img src="docs/readme/en/title-install.svg" width="100%" alt="Install"></a></p>

1. Download **`MineControl-Setup-<version>.exe`** from the
   [latest release](https://github.com/Lenular91/MineControl/releases/latest).
2. Run it. The installer is not signed: if Windows shows *“Windows protected
   your PC”*, click **More info**, then **Run anyway**.
3. MineControl opens in its own window. Closing it keeps it running in the
   background, with an icon next to the clock.

Your servers, worlds and backups live in `%LOCALAPPDATA%\MineControl`.
Updating MineControl never touches them, and uninstalling keeps them unless
you ask to delete them.

A Linux mini PC that stays on? Follow [the Linux guide](docs/LINUX.md) (in French),
from Proxmox to a server open to your friends.

> **Version 1.1.0 is on its way.** The Hanami look, the minigames, Fallen Kingdom
> and the import of worlds come with it. To try them today, run MineControl
> [from its source](#build-from-source).

<p id="your-first-server"><a href="#your-first-server"><img src="docs/readme/en/title-first-server.svg" width="100%" alt="Your first server"></a></p>

Open **Serveurs**, click **Nouveau serveur** (new server), then:

1. choose the software and the Minecraft version;
2. set the name, memory, port, players, message and icon;
3. read and accept the [Minecraft EULA](https://aka.ms/MinecraftEULA)
   (MineControl never accepts it for you);
4. MineControl installs everything and the server is ready to start.

<p align="center">
<a href="docs/images/create-server.png"><img src="docs/images/create-server.png" width="408" alt="Server creation, step by step"></a>
<a href="docs/images/identity.png"><img src="docs/images/identity.png" width="408" alt="Server icon and coloured message, with their preview"></a>
</p>

The full [user guide](docs/GUIDE.md) is in French.

<p id="minigames-evening"><a href="#minigames-evening"><img src="docs/readme/en/title-minigames.svg" width="100%" alt="Minigames evening"></a></p>

In **Nouveau serveur**, the **Mini-jeux** tab installs a Japanese lobby, the games
and their settings. Your friends join, then pick a game with the compass or at its
portal, alone or as a group with `/party`:

<p align="center">
<a href="#minigames-evening"><img src="docs/readme/en/game-bedwars.svg" width="144" alt="BedWars: Protect your bed and break those of the other islands."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-rush.svg" width="144" alt="Rush: Bridge the gap at full speed and blow up the bed opposite."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-shiro.svg" width="144" alt="Shiro: Climb the other castle and dive into its pool ten times."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-hikabrain.svg" width="144" alt="Hikabrain: Cross a narrow bridge and touch the bed opposite, five times."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-the-towers.svg" width="144" alt="The Towers: Cross the void and jump into the other pool, ten times."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-gun-game.svg" width="144" alt="Gun Game: Ten weapons, one after the other, down to a plain fan."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-peinture.svg" width="144" alt="Paint battle: Cover the giant sheet with your colour in three minutes."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-banniere.svg" width="144" alt="Capture the flag: Steal the banner of the other fort and bring it back, three times."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-tnt-run.svg" width="144" alt="TNT Run: The floor disappears under your feet, the last one standing wins."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-spleef.svg" width="144" alt="Spleef: Break the snow under the others without falling yourself."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-de-a-coudre.svg" width="144" alt="Dé à coudre: Jump into the pool in turn: each jump leaves less water."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-block-party.svg" width="144" alt="Block Party: Dance, then run to the right colour: the rest of the floor disappears."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-jump.svg" width="144" alt="Jump: A parkour race up to the pagoda, alone or with others."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-bateaux.svg" width="144" alt="Boat race: Three laps on ice, on six tracks, up to the stars."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-dropper.svg" width="144" alt="Dropper: Fall down six wells, dodge everything and land in the water."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-elytres.svg" width="144" alt="Elytra race: Fly from ring to ring, over six worlds."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-hide-and-seek.svg" width="144" alt="Hide and Seek: Turn into an object of the village and stay still."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-murder.svg" width="144" alt="Murder: One murderer hides in a Japanese inn, unmask them before it is too late."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-loup-garou.svg" width="144" alt="Loup-garou: Werewolves among the villagers: debate by the fire, then vote."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-hanako.svg" width="144" alt="Hanako: All together in a haunted school: find the talismans, then run."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-kamikakushi.svg" width="144" alt="Kamikakushi: The last train stops in the woods. Somebody is counting out there."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-imposteur.svg" width="144" alt="The impostor: Everybody has tasks on the ship, but one of you is pretending."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-build-battle.svg" width="144" alt="Build Battle: Everybody builds the same theme, then gives a mark to the others."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-pictionary.svg" width="144" alt="Pictionary: Draw a word on the great canvas, the others guess it."></a>
<a href="#minigames-evening"><img src="docs/readme/en/game-telephone.svg" width="144" alt="Drawn telephone: A sentence, a drawing, a sentence: nothing ends as planned."></a>
</p>

<details>
<summary>The rules in one sentence</summary>

**PvP**

- **BedWars**: protect your bed and break those of the other islands.
- **Rush**: bridge the gap at full speed and blow up the bed opposite.
- **Shiro**: climb the other castle and dive into its pool ten times.
- **Hikabrain**: cross a narrow bridge and touch the bed opposite, five times.
- **The Towers**: cross the void and jump into the other pool, ten times.
- **Gun Game**: ten weapons, one after the other, down to a plain fan.
- **Paint battle**: cover the giant sheet with your colour in three minutes.
- **Capture the flag**: steal the banner of the other fort and bring it back, three times.

**Elimination**

- **TNT Run**: the floor disappears under your feet, the last one standing wins.
- **Spleef**: break the snow under the others without falling yourself.
- **Dé à coudre**: jump into the pool in turn, each jump leaves less water.
- **Block Party**: dance, then run to the right colour, the rest of the floor disappears.

**Races**

- **Jump**: a parkour race up to the pagoda, alone or with others.
- **Boat race**: three laps on ice, on six tracks, up to the stars.
- **Dropper**: fall down six wells, dodge everything and land in the water.
- **Elytra race**: fly from ring to ring, over six worlds.

**Mystery**

- **Hide and Seek**: turn into an object of the village and stay still.
- **Murder**: one murderer hides in a Japanese inn, unmask them before it is too late.
- **Loup-garou**: werewolves among the villagers, debate by the fire, then vote.
- **Hanako**: all together in a haunted school, find the talismans, then run.
- **Kamikakushi**: the last train stops in the woods, and somebody is counting out there.
- **The impostor**: everybody has tasks on a flying ship, but one of you is pretending.

**Creation**

- **Build Battle**: everybody builds the same theme, then gives a mark to the others.
- **Pictionary**: draw a word on the great canvas, the others guess it.
- **Drawn telephone**: a sentence, a drawing, a sentence, and nothing ends as planned.

</details>

The PvP games are played 1v1, 2v2, 3v3 or 4v4, and BedWars with up to four teams
(1v1v1v1, 2v2v2v2...); Hikabrain stops at 3v3, and Gun Game has no teams. Pick the size as you enter: several games
run at the same time, each in its own room. While you wait for an
opponent, you can train against the clock. Jump, Dropper, the boat race and the elytra race can also be played alone,
and the server keeps your best times. So can Hanako and Kamikakushi, if you dare.

The Dropper has six maps, the elytra race two, the Jump and Hide and Seek three each, one of them dark, drawn
from Japanese horror stories. You choose as you enter.

In the lobby, every player has a profile: their games, wins, records and 28 achievements, which
unlock titles, trails of petals and victory effects. They are only for show: none of them helps to win.

From the server's **Soirée** (evening) tab, you send everyone to the next game
and follow the scores. The lobby shows the ranking, with the three best players on a podium.

<img src="docs/images/minigames.png" width="100%" alt="Creating a minigames server, with its games sorted by category">

<p id="make-it-yours"><a href="#make-it-yours"><img src="docs/readme/en/title-themes.svg" width="100%" alt="Make it yours"></a></p>

MineControl opens in **Hanami**, the Japanese garden of its minigames lobby. On
the dashboard, each server has its own paper lantern, lit while it runs.

Prefer another mood? **Paramètres** (settings) has three more scenes, eight
accent colors, the size of the interface and what the dashboard shows. Changes
apply at once, and each device keeps its own.

<img src="docs/images/themes.png" width="100%" alt="Settings with the four themes and the accent colors">

<p id="security"><a href="#security"><img src="docs/readme/en/title-security.svg" width="100%" alt="Security"></a></p>

- MineControl listens on `127.0.0.1` only: the admin interface is never
  reachable from the Internet.
- Remote access goes through your own private Tailscale network, with a
  password, and is off until you turn it on.
- The Minecraft EULA is only ever accepted by you.
- Server processes are started directly, never through a shell; file
  operations stay inside MineControl's folders.
- Destructive actions ask for confirmation, and servers are always stopped
  gracefully first.

<p id="build-from-source"><a href="#build-from-source"><img src="docs/readme/en/title-source.svg" width="100%" alt="Build from source"></a></p>

You need Windows 11, [uv](https://docs.astral.sh/uv/)
(`winget install astral-sh.uv`) and Node.js 24
(`winget install OpenJS.NodeJS.LTS`). Then, in the folder of the repository:

```bat
start.cmd
```

The upcoming 1.1.0 opens at http://127.0.0.1:8791. It keeps its data in
`%LOCALAPPDATA%\MineControl-preview`, away from an installed MineControl and its
servers.

- **Your own data folder.** If `MINECONTROL_DATA_DIR` is set on your PC, run
  `scripts\preview.cmd` instead: it ignores this variable. `start.cmd` and
  `scripts\app.cmd` refuse the standard folder of the installed version.
- **Before upgrading**, back up your data: version 1.0.0 cannot reopen a database
  migrated to revision 0021.
- **To build the installer**, add [Inno Setup](https://jrsoftware.org/isinfo.php)
  and run `scripts\build-installer.cmd`. [CONTRIBUTING.md](CONTRIBUTING.md) lists
  the checks to run.

<p align="center">
<a href="https://react.dev"><img src="docs/readme/stack/react.svg" alt="React"></a>
<a href="https://www.typescriptlang.org"><img src="docs/readme/stack/typescript.svg" alt="TypeScript"></a>
<a href="https://vite.dev"><img src="docs/readme/stack/vite.svg" alt="Vite"></a>
<a href="https://tailwindcss.com"><img src="docs/readme/stack/tailwind.svg" alt="Tailwind CSS"></a>
<a href="https://ui.shadcn.com"><img src="docs/readme/stack/shadcn.svg" alt="shadcn/ui"></a>
<a href="https://recharts.org"><img src="docs/readme/stack/recharts.svg" alt="Recharts"></a>
<br>
<a href="https://www.python.org"><img src="docs/readme/stack/python.svg" alt="Python"></a>
<a href="https://fastapi.tiangolo.com"><img src="docs/readme/stack/fastapi.svg" alt="FastAPI"></a>
<a href="https://docs.pydantic.dev"><img src="docs/readme/stack/pydantic.svg" alt="Pydantic"></a>
<a href="https://www.sqlalchemy.org"><img src="docs/readme/stack/sqlalchemy.svg" alt="SQLAlchemy"></a>
<a href="https://sqlite.org"><img src="docs/readme/stack/sqlite.svg" alt="SQLite"></a>
<a href="https://github.com/giampaolo/psutil"><img src="docs/readme/stack/psutil.svg" alt="psutil"></a>
</p>

<p id="documentation"><a href="#documentation"><img src="docs/readme/en/title-documentation.svg" width="100%" alt="Documentation"></a></p>

- [User guide](docs/GUIDE.md) (French)
- [Architecture](docs/ARCHITECTURE.md) and [decision records](docs/adr/README.md) (French)
- [Development](docs/DEVELOPMENT.md) and [roadmap](docs/ROADMAP.md) (French)
- [Changelog](CHANGELOG.md)

<p id="license" align="center">
<a href="#top"><img src="docs/readme/en/farewell.svg" width="100%" alt="The sun is up. Your worlds are saved."></a>
</p>

<p align="center">
<a href="LICENSE">MIT license</a> © 2026 Lenular91. MineControl is not affiliated with Mojang Studios or Microsoft.<br>
Minecraft is a trademark of Mojang Synergies AB.
</p>
