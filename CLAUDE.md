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
- Anthracite and black surfaces.
- Purple accents.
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

Never rewrite large parts of the project without justification.

Never claim that a feature works without testing it.

## Current development priority

Phase 35 covers reliability and access controls. See [the roadmap](docs/ROADMAP.md)
and [ADR 0043](docs/adr/0043-stabilisation.md) for scope and pending Windows checks.
Use a separate data directory for tests. The preview launcher uses its own profile.

Do not implement all Minecraft server management features at once. Build the foundations first.
