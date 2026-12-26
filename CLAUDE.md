# CLAUDE.md – MineControl

## Project overview

MineControl is a local web application for creating, launching, managing and monitoring Minecraft servers on Windows 11.

The initial target is a single-user local installation. The architecture must remain modular and extensible to support remote server management in the future.

The main priority is to build a fully functional product, not a static dashboard or a visual prototype.

## Technology stack

### Frontend

- React
- TypeScript
- Vite
- Tailwind CSS
- shadcn/ui
- Recharts

### Backend

- Python
- FastAPI
- Pydantic
- SQLAlchemy
- SQLite
- WebSockets
- asyncio
- psutil

### Testing

- Pytest
- Vitest (pure frontend logic, `src/**/*.test.ts`)
- Playwright

## Architecture principles

- Keep frontend and backend separated.
- Use REST APIs for standard operations.
- Use WebSockets for real-time communication.
- Separate business logic from API routes.
- Use dedicated services for process management, downloads and monitoring.
- Keep database models, schemas and services independent.
- Store user data outside the source repository.
- Never commit Minecraft worlds, server binaries, backups or secrets.

## Minecraft management rules

- Support all Minecraft versions available in the official version manifest, subject to their runtime requirements.
- Clearly distinguish releases, snapshots and historical versions.
- Do not assume that Paper or another server implementation supports every Minecraft version.
- Verify implementation availability before installation.
- Detect the required Java runtime for each version.
- Never automatically accept the Minecraft EULA.
- Use official and trusted download sources.
- Verify downloads when checksums or signatures are available.
- Run Minecraft instances as independent Java processes.
- Do not use shell command concatenation to execute server processes.
- Keep references to active processes and manage their lifecycle safely.

## Security rules

- Bind the backend to 127.0.0.1 by default.
- Never expose the administration API publicly. The only remote access allowed
  is through Tailscale Serve to 127.0.0.1 on the user's own private network,
  password-protected and disabled by default (ADR 0031); remote requests can
  never change the remote access settings.
- Validate all incoming API data.
- Prevent path traversal.
- Restrict file operations to authorized MineControl directories.
- Never execute arbitrary operating system commands received from the frontend.
- Protect secrets and API keys.
- Require explicit confirmation for destructive operations.
- Never terminate a server forcefully when a graceful shutdown is possible.

## Frontend guidelines

- Use strict TypeScript.
- Build reusable components.
- Keep components small and maintainable.
- Use a consistent design system.
- Implement loading, empty, success and error states.
- Avoid fake statistics or simulated server statuses.
- Ensure responsive layouts.
- Keep the interface professional with a subtle gaming identity.

## Design direction

MineControl uses a hybrid professional/gaming visual identity.

- Dark interface.
- Hanami is the default theme: a Japanese garden at night, lit by lanterns
  (ADR 0057). Three other themes stay available.
- Indigo and plum surfaces, cherry pink accents. Red only means danger.
- Subtle neon details.
- Clean typography.
- Modern cards and charts.
- Clear navigation.
- Minimal and purposeful animations.

Avoid excessive gradients, unnecessary animations and cluttered layouts.

## Code quality

- Follow existing project conventions.
- Add type annotations to Python code.
- Use Pydantic for API validation.
- Handle exceptions explicitly.
- Add tests for important business logic.
- Do not duplicate existing functionality.
- Do not introduce unnecessary dependencies.
- Keep documentation up to date.

## Development workflow

Before implementing a feature:

1. Inspect the existing project structure.
2. Identify the relevant components and services.
3. Explain the proposed implementation.
4. Identify potential risks.
5. Implement in small, testable steps.
6. Run relevant tests.
7. Report modified files and remaining issues.

For a bug, reproduce it with a failing test before fixing it. Review the branch
diff before merging a phase, whoever wrote it.

Never rewrite large parts of the project without justification.

Never claim that a feature works without testing it.

## Commands

Run backend commands from `backend/` and frontend commands from `frontend/`.
See [the development guide](docs/DEVELOPMENT.md) for the full setup.

| Need | Command |
|---|---|
| Backend checks | `uv run ruff check`, `uv run ruff format --check`, `uv run mypy` |
| Backend tests | `uv run pytest tests/unit/test_x.py` (full suite: 6 to 7 minutes) |
| Frontend checks | `npm run typecheck`, `npm run lint`, `npm run check:contrast`, `npm run build` |
| Frontend unit tests | `npm test` (under a second) |
| Frontend page tests | `npx playwright test e2e/x.spec.ts` (full suite: about 2 minutes) |
| API types | `npm run api:types` after any API change, then commit `schema.ts` |
| Preview | `scripts\preview.cmd` from the root (port 8791, its own test profile) |

- For a small fix, run the related tests, `npm test`, ruff, mypy, typecheck
  and lint. Run every suite before a push or a merge.
- The preview runs the user's test servers. Before restarting it, ask, then stop
  each server gracefully.
- Do not run Prettier: the frontend has no Prettier setup.

## Git

- Work on a branch. Push or merge into `main` only when the user asks.
- Put `[skip ci]` in the subject of commits and merges. Each push to `main` runs
  the Windows CI and uses limited Actions minutes.
- Stage files by name. The repository is public: no personal data in files,
  commits or test data.
- Publish a tag or a release only after the user agrees.

Two Claude Code hooks in `.claude/` help with this: one formats and lints each
backend Python file changed with Edit or Write, the other refuses a commit or a
merge without `[skip ci]`. Files changed from a shell are not linted by the hook.

## Language and texts

- Answer the user in French. Write code, comments and commits in English.
- The interface and the guides in `docs/` are in French, the changelog in English.
- Do not use em dashes in published texts (README, changelog, docs, releases).
- Update `CHANGELOG.md` (first section, `[Unreleased]`) with each visible change.

## FallenKingdom plugin

Facts checked on version 2.24.10. Never modify or redistribute the plugin.

- It writes `save.yml` every 5 minutes and when it stops. Changes made in game are
  followed from the console until then (`services/fk_console.py`).
- Stopping a game also cancels these saves until the server restarts. At start-up, it
  resumes the game found in `save.yml`.
- `/fk game start` prints nothing in the console, but a second one is refused, which
  confirms the first. `/fk game stop` must be sent twice.
- `fk team chestsRoom offset 99` is always refused, and its answer tells whether a game runs.
- Accepted commands answer with `[Fk]`, errors do not. Match the exact answer
  expected for a command, never just any `[Fk]` line.
- Lock chest names are not unique: identify a chest by its position.
- Reading the map never saves the world. Only the user's button does.

## Current status

Phases 1 to 49 are in `main`, except the unchecked items of
[the roadmap](docs/ROADMAP.md), which are mostly checks in a real game. Read the
matching ADR in `docs/adr/` before changing a feature.

Use a separate data directory for tests (`MINECONTROL_DATA_DIR`). Never use the
user's real servers for a test.
