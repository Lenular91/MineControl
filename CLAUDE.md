# CLAUDE.md – MineControl

MineControl is a local web application that creates, launches, manages and monitors Minecraft servers. It runs on
Windows 11 and, since ADR 0065, as a service on Debian. It also ships **Hanami**, a Paper server of 25 minigames drawn
by `tools/minigames`, and a Fallen Kingdom map drawn by `tools/fkmap`. One person uses each installation. Build a
product that works, never a static dashboard or a prototype.

## Where things are

| Folder | What |
|---|---|
| `backend/src/minecontrol/` | FastAPI, Pydantic, SQLAlchemy, SQLite, asyncio: `api/` (routes), `services/` (logic), `db/` |
| `frontend/src/` | React, strict TypeScript, Vite, Tailwind, shadcn/ui, Recharts |
| `tools/minigames/` | the generator of Hanami; what it builds: `backend/src/minecontrol/assets/minigames.zip` |
| `tools/robots/`, `tools/dev/` | robots that play the minigames; scripts to test, compare and measure |
| `docs/` | `adr/` (decisions: read the matching one before changing a feature), `ROADMAP.md`, `DEVELOPMENT.md` |

Details load when a file of the folder is opened with Read, Write or Edit, **not from the shell**. Working from the shell, read first:
- minigames: `.claude/rules/hanami.md`
- Fallen Kingdom: `.claude/rules/fallen-kingdom.md`
- database and migrations: `.claude/rules/database.md`

Skills: `/hanami-jeu` (add a game or a map), `/hanami-verif` (build, compare, play, measure), `/livraison` (review, full
suites, Linux package, Discord text).

## Product and security rules

- The API listens on 127.0.0.1. Never expose it. The only remote access is Tailscale Serve to 127.0.0.1, with a
  password, off by default (ADR 0031); remote requests can never change the remote access settings.
- Never accept the Minecraft EULA automatically. Never kill a server that can be stopped properly.
- Validate all API input. Keep file operations inside MineControl's folders, prevent path traversal.
- Never run a command received from the frontend, never build a shell command by joining strings.
- Official download sources only, checksums verified. Ask for a confirmation before anything destructive.
- User data lives outside the repository. Never commit worlds, server files, plugin jars, backups or secrets.
- Every version of the official manifest is supported; releases, snapshots and historical ones are told apart. Check
  that Paper or a loader exists for a version, and which Java it needs: never assume it.

## Code

- Routes hold no logic. Models, schemas and services stay independent. REST for operations, WebSocket for live data.
- Type Python code, handle exceptions explicitly, reuse what exists, add no dependency without a need.
- Interface: small reusable components; loading, empty, success and error states; responsive; no invented number or status.
- Look: dark, professional with a light gaming touch. Hanami is the default theme (ADR 0057): indigo and plum
  surfaces, cherry pink accents, red only for danger. Few gradients, few animations.

## Workflow

1. Look at the existing code and ADR, say what you will do and the risks, then go in small tested steps.
2. For a bug, write the failing test first. Never say that something works without having tried it.
3. Review the branch diff before merging, whoever wrote it. Never rewrite large parts without a reason.
4. Test with a separate `MINECONTROL_DATA_DIR`, never with the user's real servers.
5. Report in a few lines: what changed, what was checked, what is left.

Spend little: search before reading, read the part you need, send independent commands together, run long work in the
background and do not poll it, filter long outputs. Subagents only when they are worth it.

## Commands

Backend commands run from `backend/`, frontend ones from `frontend/`, `tools/` ones from the root.

| Need | Command |
|---|---|
| Backend checks | `uv run ruff check`, `uv run ruff format --check`, `uv run mypy` |
| Some backend tests | `uv run pytest tests/unit/test_x.py` |
| Every backend test | `backend/.venv/Scripts/python -X utf8 tools/dev/suite.py` (about 6 minutes, in the background) |
| Frontend checks | `npm run typecheck`, `npm run lint`, `npm run check:contrast`, `npm run build` |
| Frontend tests | `npm test` (a second), `npx playwright test e2e/x.spec.ts` (all: 2 minutes) |
| API types | `npm run api:types` after any API change, then commit `schema.ts` |
| Preview | `scripts\preview.cmd` (port 8791, its own test profile) |

- Small fix: related tests, `npm test`, ruff, mypy, typecheck, lint. Every suite: before a push or a merge.
- The preview runs the user's test servers: ask before restarting it, then stop each server properly.
- Never run Prettier: the frontend has no setup for it.

## Git

- Work on a branch. Push, merge into `main`, tag, release or deploy only when the user asks.
- `[skip ci]` in the subject of every commit and merge: a push to `main` runs the Windows CI, whose minutes are limited.
- The repository is public: no personal data, no path of a computer, no secret. Stage files by name.
- `.githooks` refuses a commit that breaks these rules (identity, secrets, personal data, Ruff, minigames sources and
  archive out of step), in under two seconds. New clone: `git config core.hooksPath .githooks`. Never use `--no-verify`.

## Texts

- Answer the user in French. Code, comments and commits in English. Interface and guides in `docs/` in French.
- No em dash in published texts (README, changelog, docs, releases).
- Each visible change goes to `CHANGELOG.md`, section `[Unreleased]`, in English.
