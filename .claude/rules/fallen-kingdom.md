---
paths:
  - "backend/src/minecontrol/services/fk_*.py"
  - "backend/src/minecontrol/services/fallen_kingdom.py"
  - "backend/src/minecontrol/api/v1/fallen_kingdom*.py"
  - "backend/tests/unit/test_fk_*.py"
  - "backend/tests/unit/test_fallen_kingdom*.py"
  - "frontend/src/features/servers/fk/**"
  - "tools/fkmap/**"
---
# Fallen Kingdom

Facts checked on version 2.24.10 of the plugin. Never modify or redistribute it.

- It writes `save.yml` every 5 minutes and when it stops. Changes made in game are followed from the console until
  then (`services/fk_console.py`).
- Stopping a game also cancels these saves until the server restarts. At start-up, it resumes the game found in `save.yml`.
- `/fk game start` prints nothing in the console, but a second one is refused, which confirms the first.
  `/fk game stop` must be sent twice.
- `fk team chestsRoom offset 99` is always refused, and its answer tells whether a game runs.
- Accepted commands answer with `[Fk]`, errors do not. Match the exact answer expected, never just any `[Fk]` line.
- Lock chest names are not unique: identify a chest by its position.
- Reading the map never saves the world. Only the user's button does.
- Players use 1.8.8 as well as recent versions: each block of `tools/fkmap/blocks.py` has both names. Try both.
- The map (`tools/fkmap/README.md`) is never installed by itself. Its build takes about 5 minutes, needs numpy, and stops by
  itself when a chest or a path cannot be reached. Installed worlds change only when they are installed again.
- `services/fallen_kingdom.py` is the longest service: put new logic in its own `fk_*.py`.
