# 0004 – Outillage et dépendances

- **Statut** : acceptée — 2026-12-04

## Décision

- **Python** : 3.12, environnement géré par `uv`, avec `uv.lock` commité. Les
  dépendances ont des bornes strictes (`>=x.y.z,<x.(y+1)`).
- **Node** : versions exactes (`.npmrc` : `save-exact`, `engine-strict`), avec
  `package-lock.json` commité.
- **TypeScript** : figé en 6.0.x, car typescript-eslint 8 exige TS < 6.1.
  openapi-typescript, qui déclare seulement TS 5, tourne avec TS 6 grâce à un
  `overrides` npm. La génération est vérifiée en CI.
- **Dépendances ajoutées à la pile de départ** : pydantic-settings,
  uvicorn[standard] (WebSockets), alembic, httpx2 (client de test de Starlette,
  successeur de httpx), react-router, @tanstack/react-query, openapi-typescript,
  ruff et mypy.
- **Ajoutée en phase 13** : PyYAML, pour lire `plugin.yml` et
  `paper-plugin.yml` avec `BaseLoader` uniquement
  ([ADR 0020](0020-plugins-paper.md)).

## Conséquences

Les installations sont reproductibles. Chaque mise à jour de dépendance est un
changement volontaire, vérifié par la CI.
