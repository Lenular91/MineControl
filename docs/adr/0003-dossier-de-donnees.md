# 0003 – Dossier de données

- **Statut** : acceptée — 2026-12-04
- **Précisée par** : [ADR 0018](0018-sauvegardes.md) (contenu de `backups/`) et
  [ADR 0019](0019-configuration-et-fichiers.md) (`cache/uploads`)

## Contexte

Mondes, sauvegardes, environnements Java et base de données doivent rester hors du dépôt Git
(règle du projet). Ils ne doivent pas non plus finir dans un dossier synchronisé
par OneDrive.

## Décision

- Le dossier par défaut est `%LOCALAPPDATA%\MineControl`. Il se change avec
  `MINECONTROL_DATA_DIR`, qui doit être un chemin absolu avec une lettre de
  lecteur.
- Les partages réseau UNC et les chemins spéciaux (`\\?\`) sont refusés : SQLite
  et les verrous de fichiers y sont peu fiables.
- Le dossier contient `database/`, `servers/`, `backups/`, `runtimes/`,
  `cache/` et `logs/`. Chaque serveur a son propre dossier, nommé par son
  identifiant et jamais par le nom saisi.
- Tout accès aux fichiers passe par `resolve_within()`.

## Conséquences

Le dossier n'est pas synchronisé entre machines. Le développement
(`scripts\dev.cmd`) utilise `MineControl-dev` pour ne jamais toucher aux
données réelles.
