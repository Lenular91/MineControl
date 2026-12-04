# MineControl

Application web locale pour créer, lancer, administrer et surveiller des
serveurs Minecraft sur Windows 11, depuis une interface centralisée.

## Démarrer

Prérequis : [uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv`)
et Node.js 24 (`winget install OpenJS.NodeJS.LTS`).

```bat
start.cmd
```

MineControl s'ouvre sur http://127.0.0.1:8000. Il n'est accessible que depuis
cette machine. Les données sont stockées dans `%LOCALAPPDATA%\MineControl`.

## Technologies

- **Frontend** : React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Recharts.
- **Backend** : Python, FastAPI, Pydantic, SQLAlchemy, SQLite, psutil.

## Documentation

- [Spécifications](docs/SPECIFICATIONS.md)
- [Architecture](docs/ARCHITECTURE.md) et [décisions (ADR)](docs/adr/README.md)
- [Développement](docs/DEVELOPMENT.md) : installation, commandes, tests, conventions
- [Feuille de route](docs/ROADMAP.md)

## Statut

Phase 1 terminée : fondations, tableau de bord des ressources de la machine.
La gestion des serveurs Minecraft arrive dans les phases suivantes.
