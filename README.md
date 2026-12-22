<div align="center">

<img src="frontend/src/assets/favicon.svg" alt="MineControl logo" width="96" height="96">

# MineControl

**Create, run and watch over your Minecraft servers from one clean app on Windows.**

[![CI](https://github.com/Lenular91/MineControl/actions/workflows/ci.yml/badge.svg)](https://github.com/Lenular91/MineControl/actions/workflows/ci.yml)
[![Release](https://img.shields.io/badge/release-v1.0.0-d8427f)](https://github.com/Lenular91/MineControl/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-d8427f)](LICENSE)
![Windows 11](https://img.shields.io/badge/Windows-11-0078D4)

English · [Français](README.fr.md)

<img src="docs/images/dashboard.png" alt="MineControl dashboard" width="900">

</div>

MineControl runs on your PC and gives you a single place to host Minecraft
Java servers for you and your friends: pick a version, click create, and
MineControl downloads the server from its official source, checks it, finds
the right Java and starts it. Then follow it live, manage players, back it up,
add mods and share it with friends. No command line, no port forwarding
guides.

> The app itself is in French.

## Features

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
| **Fallen Kingdom** | Split players into teams, import maps, place bases on an interactive plan, customize the rules and scoreboard, follow plugin confirmations and replay on the same map. |
| **Minigames** | A server ready to play for your evenings with friends: a Japanese-style lobby, four games and scores kept by MineControl. |
| **Server identity** | Your own server icon and a two-line coloured message, with a live preview of Minecraft's server list. |
| **Themes** | Hanami, cherry trees lit by lanterns at night, or one of three other scenes, with eight accent colors. |
| **Play with friends** | Enable the whitelist before opening an Internet port via UPnP. Public access without a whitelist requires explicit consent. |
| **Transfer and sharing** | Private transfers include backups and Fallen Kingdom settings. The map-only ZIP contains standard dimensions. |
| **Reliability** | Restart after a crash, daily restart with an in-game countdown, start with MineControl. |
| **Remote access** | Manage your servers from your phone through a private Tailscale network, password protected and off by default. |

<div align="center">
<img src="docs/images/server.png" alt="A server's page: live console and measures" width="900">
</div>

## Install

1. Download **`MineControl-Setup-<version>.exe`** from the
   [latest release](https://github.com/Lenular91/MineControl/releases/latest).
2. Run it. The installer is not signed: if Windows shows *“Windows protected
   your PC”*, click **More info**, then **Run anyway**.
3. MineControl opens in its own window. Closing it keeps it running in the
   background, with an icon next to the clock.

Your servers, worlds and backups live in `%LOCALAPPDATA%\MineControl`.
Updating MineControl never touches them, and uninstalling keeps them unless
you ask to delete them.

## Your first server

**Servers → New server**, then:

1. choose the software and the Minecraft version;
2. set the name, memory, port, players, message and icon;
3. read and accept the [Minecraft EULA](https://aka.ms/MinecraftEULA)
   (MineControl never accepts it for you);
4. MineControl installs everything and the server is ready to start.

<div align="center">
<img src="docs/images/create-server.png" alt="Server creation wizard" width="900">
</div>

<div align="center">
<img src="docs/images/identity.png" alt="Server icon and coloured message with its preview" width="900">
</div>

The full user guide (in French) is in [docs/GUIDE.md](docs/GUIDE.md).

## Make it yours

MineControl opens in **Hanami**, the Japanese garden of its minigames lobby. On
the dashboard, each server has its own paper lantern, lit while it runs.

Prefer another mood? **Paramètres** (settings) has three more scenes, eight
accent colors, the size of the interface and what the dashboard shows. Changes
apply at once, and each device keeps its own.

<div align="center">
<img src="docs/images/themes.png" alt="Settings with the four themes and the accent colors" width="900">
</div>

## Minigames evening

In **New server**, the **Mini-jeux** tab installs the lobby, the games and their
settings. Your friends join and pick a portal:

- **TNT Run**: the floor disappears under your feet, the last one standing wins;
- **Spleef**: break the snow under the others without falling yourself;
- **Jump**: a parkour race up to the pagoda, alone or with others;
- **Hide and Seek**: turn into an object of the village and stay still.

From the server's **Soirée** (evening) tab, you send everyone to the next game
and follow the scores.

<div align="center">
<img src="docs/images/minigames.png" alt="Creating a minigames server with its four games" width="900">
</div>

## Security

- MineControl listens on `127.0.0.1` only: the admin interface is never
  reachable from the Internet.
- Remote access goes through your own private Tailscale network, with a
  password, and is off until you turn it on.
- The Minecraft EULA is only ever accepted by you.
- Server processes are started directly, never through a shell; file
  operations stay inside MineControl's folders.
- Destructive actions ask for confirmation, and servers are always stopped
  gracefully first.

## Build from source

**Trying the upcoming 1.1.0 build.** With the prerequisites below,
run `scripts\preview.cmd`. It uses `%LOCALAPPDATA%\MineControl-preview` and
port 8791. The installed version keeps its usual data.

By default, `start.cmd` and `scripts\app.cmd` use the same preview profile.
They reject the standard installed data folder even if `MINECONTROL_DATA_DIR`
points to it. For installations with a custom production folder, use
`scripts\preview.cmd` to override inherited paths. Back up your data before
upgrading. Version 1.0.0 cannot reopen a database migrated to revision 0021.

Requirements: Windows 11, [uv](https://docs.astral.sh/uv/)
(`winget install astral-sh.uv`) and Node.js 24 (`winget install OpenJS.NodeJS.LTS`).

```bat
start.cmd
```

MineControl opens at http://127.0.0.1:8791. To build the installer, add
[Inno Setup](https://jrsoftware.org/isinfo.php) and run
`scripts\build-installer.cmd`. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
checks to run.

**Stack:** React, TypeScript, Vite, Tailwind CSS, shadcn/ui and Recharts in
front; Python, FastAPI, Pydantic, SQLAlchemy, SQLite and psutil behind.

## Documentation

- [User guide](docs/GUIDE.md) (French)
- [Architecture](docs/ARCHITECTURE.md) and [decision records](docs/adr/README.md) (French)
- [Development](docs/DEVELOPMENT.md) and [roadmap](docs/ROADMAP.md) (French)
- [Changelog](CHANGELOG.md)

## License

[MIT](LICENSE) © 2026 Lenular91.

MineControl is not affiliated with Mojang Studios or Microsoft. Minecraft is a
trademark of Mojang Synergies AB.
