# 0006 – SQLite et migrations

- **Statut** : acceptée — 2026-12-04

## Décision

- SQLAlchemy 2.1 en mode synchrone : les routes s'exécutent dans le pool de
  threads. C'est suffisant pour SQLite et ça évite `aiosqlite` et `greenlet`.
- Réglages de chaque connexion : WAL, `synchronous=NORMAL`, `foreign_keys=ON`,
  `busy_timeout` de 5 s. Le mode transactionnel de Python 3.12
  (`autocommit=False`) rend les créations et modifications de tables
  annulables. Les réglages sont posés avant ce mode, car SQLite les ignore
  dans une transaction.
- **Première écriture d'une transaction** : elle ouvre une transaction neuve avec
  `BEGIN IMMEDIATE`, qui attend son tour. Sinon, SQLite répond aussitôt « database is
  locked » à qui lit puis écrit quand un autre a écrit entre les deux, sans tenir compte
  de `busy_timeout`. En échange, les lectures faites avant peuvent dater d'un instant.
- **Migrations Alembic appliquées au démarrage :**
  1. refus de démarrer si la base est à une révision inconnue (version plus
     récente de MineControl) ;
  2. copie de la base existante (API de sauvegarde SQLite) dans
     `database/pre-migration/`, en gardant les 5 dernières ;
  3. mise à jour en **une seule transaction** (`transactional_ddl=True`), sans
     contrôle des clés étrangères ;
  4. `PRAGMA foreign_key_check` avant validation ; en cas d'échec, tout est
     annulé.

## Conséquences

- Désactiver le contrôle des clés étrangères pendant la migration évite un vrai
  piège : le mode « batch » recrée les tables, et avec ce contrôle actif, la
  suppression de l'ancienne table effacerait en cascade les lignes liées. Un
  test le vérifie.
- Une migration ratée n'abîme jamais la base, et une copie reste disponible.
