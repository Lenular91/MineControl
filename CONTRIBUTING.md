# Contributing to MineControl

Thanks for your interest! Bug reports and ideas are welcome in the
[issues](https://github.com/Lenular91/MineControl/issues).

## Getting started

MineControl targets **Windows 11**. You need [uv](https://docs.astral.sh/uv/)
(`winget install astral-sh.uv`) and Node.js 24 (`winget install OpenJS.NodeJS.LTS`).

```bat
scripts\preview.cmd   :: try the built interface with a separate data folder on port 8791
start.cmd             :: browser preview, respects a custom data folder and port
scripts\dev.cmd       :: backend with auto-reload + Vite dev server
```

`dev.cmd` keeps its data in `%LOCALAPPDATA%\MineControl-dev`, away from your
real servers. See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) (French) for the
full guide.

## Before opening a pull request

Run the same checks as the CI:

```bat
cd backend
uv run ruff check & uv run ruff format --check & uv run mypy & uv run pytest

cd ..\frontend
npm run typecheck & npm run lint & npm run check:contrast & npm run build
npm test
npm run test:e2e
```

Tests never use the Internet, never install a real Java and never run a real
Minecraft server.

## Ground rules

- The Minecraft EULA is never accepted automatically: only by the user.
- The backend listens on `127.0.0.1`; the admin API is never exposed publicly.
- No operating system command ever comes from the frontend; server processes
  are started without a shell.
- File operations stay inside MineControl's own folders.
- Destructive actions ask for confirmation; a graceful stop always comes
  before a forced one.
- Architecture decisions are recorded as ADRs in [docs/adr](docs/adr/README.md).
