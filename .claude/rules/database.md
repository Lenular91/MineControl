---
paths:
  - "backend/src/minecontrol/db/**"
  - "backend/alembic.ini"
  - "backend/tests/unit/test_database.py"
---
# Database (SQLite, SQLAlchemy synchronous, Alembic, ADR 0006)

- Migrations run by themselves at start-up, in one transaction, after a copy to `database/pre-migration/`. Foreign keys are off
  meanwhile and checked before the commit: "batch" mode rebuilds tables, and would delete linked rows otherwise.
- New migration, from `backend/`, with `MINECONTROL_DATA_DIR` set to a throwaway folder: `uv run alembic upgrade head`,
  then `uv run alembic revision --autogenerate -m "..."`. Name it like its neighbours (`<date>_<number>_<what>.py`), read it
  again: autogenerate misses `CHECK` constraints and changes of names.
- `test_migration_matches_models` compares models and migrations. Test a migration on a database **with rows in it**.
- Never change a migration that is in `main`: installed bases have run it. Add another one.
- An existing base must keep everything: a new column is nullable or has a `server_default`, and nothing is granted by default.
- The first write of a transaction opens a new one with `BEGIN IMMEDIATE`, against « database is locked »: what was read
  before may be a moment old. Keep write transactions short, with no download, process or `await` inside.
- A base newer than the application is refused at start-up. Going back to an older version needs the copy.
