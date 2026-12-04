# 0007 – Le backend sert l'interface compilée

- **Statut** : acceptée — 2026-12-04

## Décision

En production, FastAPI sert `frontend/dist` sur la même origine que l'API :
- `/api`, `/ws` et la documentation restent prioritaires ;
- les fichiers de `/assets` (noms avec empreinte) sont mis en cache pour un
  an ; `index.html` est revalidé à chaque chargement ;
- les autres chemins renvoient `index.html` (routes React), sauf un fichier
  manquant avec extension, qui donne une 404 ;
- les chemins sont résolus uniquement à l'intérieur du dossier de l'interface.

`start.cmd` reconstruit l'interface à chaque lancement (environ 1 s). En
développement, Vite relaie `/api` et `/ws`.

## Conséquences

Un seul processus et un seul port, sans CORS. L'origine est la même en
production et dans les tests de bout en bout.
