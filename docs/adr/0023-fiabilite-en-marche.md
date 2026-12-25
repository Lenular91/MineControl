# 0023 – Fiabilité en marche : relance, redémarrage quotidien, démarrage avec MineControl

- **Statut** : acceptée, implémentée (phase 16) — 2026-12-06
- **Précise** : [ADR 0002](0002-cycle-de-vie-des-serveurs.md) (les serveurs
  vivent avec MineControl) et
  [ADR 0014](0014-creation-et-cycle-de-vie-des-serveurs.md) (démarrage,
  arrêt, raisons de fin d'une exécution)

## Contexte

Un serveur qui plante reste arrêté jusqu'à ce que quelqu'un le voie. Un
serveur qui tourne des jours finit par perdre en fluidité, et beaucoup
d'hébergeurs le redémarrent chaque nuit. Enfin, après un redémarrage du PC,
il faut rouvrir MineControl puis démarrer chaque serveur à la main.

Choix validés au questionnaire :

- relance après un plantage, 3 fois en 10 min au plus ;
- redémarrage programmé chaque jour, avec un compte à rebours dans le chat ;
- démarrage avec MineControl ;
- pas de sauvegarde avant le redémarrage quotidien (les sauvegardes
  automatiques existent déjà, [ADR 0018](0018-sauvegardes.md)).

Tout est **optionnel, par serveur, et désactivé par défaut** : l'utilisateur
choisit.

## Décision

### Réglages

- Trois colonnes de `servers` (migration `0008`) : `restart_on_crash`
  (booléen), `daily_restart_minute` (minute de la journée, 0 à 1439, ou
  `NULL`), `start_with_app` (booléen). Toutes à faux ou `NULL` pour les
  serveurs existants.
- `PUT /servers/{id}/reliability` : `{restart_on_crash, daily_restart_time,
  start_with_app}`, l'heure en `HH:MM` ou `null`, les trois champs requis.
  Accepté serveur arrêté ou en marche ; s'applique tout de suite.
  Événement `server.reliability_changed`.
- Interface : carte « Fiabilité » dans l'onglet Réglages, avec ce que fait
  chaque option et ses limites.

### Relance après un plantage

- Seul un plantage compte : le processus est sorti seul avec une erreur
  (raison `crashed`). Un arrêt demandé (bouton, `stop` dans la console), un
  arrêt forcé ou la fermeture de MineControl ne relancent jamais. Un serveur
  tué depuis le Gestionnaire des tâches est vu comme un plantage : Windows ne
  dit pas qui l'a tué. L'interface le précise.
- `ProcessManager.exit_listeners` : appelés après chaque sortie enregistrée,
  sauf quand MineControl se ferme. `CrashRestarter.on_exit` y est inscrit.
- Au plus 3 relances sur 10 min glissantes, après 10 s, 30 s puis 1 min. Au
  4ᵉ plantage, MineControl abandonne et le dit (`server.crash_restart_abandoned`,
  niveau erreur) : un serveur qui plante en boucle a un vrai problème, que le
  diagnostic explique ([ADR 0021](0021-diagnostic-et-performances.md)).
- À l'échéance, rien ne se passe si le serveur a été démarré, supprimé ou si
  l'option a été désactivée entre-temps. Une relance refusée (port pris,
  EULA…) est notée (`server.crash_restart_failed`).
- L'API dit ce qui va se passer : `crash_restart` (`at`, `attempt`,
  `max_attempts`) tant que la relance attend, `crash_restart_abandoned`
  après l'abandon, jusqu'au démarrage suivant. Un démarrage par l'utilisateur
  redonne droit à 3 relances.
- Minuteries en mémoire : fermer MineControl les annule.

### Redémarrage quotidien

- `DailyRestarts` lit l'heure de chaque serveur à chaque seconde, sur
  l'horloge du PC (heure locale) : un changement d'heure ou une désactivation
  s'applique aussitôt, compte à rebours compris.
- Seul un serveur prêt est redémarré ; un serveur arrêté reste arrêté.
- Joueurs prévenus par `say` 5 min, 1 min, 30 s et 10 s avant. Un serveur
  qui devient prêt pendant le compte à rebours reçoit un seul message, avec
  le temps qui reste vraiment. L'API donne `scheduled_restart_at` pendant le
  compte à rebours ; l'interface l'affiche à la seconde.
- À l'heure, un redémarrage propre, comme le bouton « Redémarrer ». Une
  sauvegarde en cours ou un serveur qui démarre ou s'arrête le retarde ;
  après 30 min, le jour est sauté et l'événement le dit.
- Une fois par jour au plus. Une heure manquée (MineControl fermé, PC en
  veille, vue plus de 90 s après) n'est pas rattrapée.

### Démarrage avec MineControl

- Au lancement, dans un fil à part : MineControl répond tout de suite.
- Les serveurs choisis démarrent par ordre de nom, un par un : chacun est
  attendu jusqu'à être prêt, arrêté ou 3 min au plus, pour ne pas demander
  toute la mémoire d'un coup.
- **Jamais sans EULA acceptée** : le démarrage passe par la même
  vérification qu'un clic (`eula_not_accepted`). MineControl n'accepte
  jamais l'EULA. Un serveur refusé est sauté, l'événement dit pourquoi, les
  suivants démarrent.
- Un serveur orphelin encore en marche est laissé tel quel. Fermer
  MineControl arrête la suite.
- MineControl lui-même ne démarre pas avec Windows : c'est hors de cette
  phase.

### Notifications

- « « X » a planté » avec la relance prévue (1/3, 2/3…), à la place de
  « s'est arrêté ».
- « « X » ne sera plus relancé » après l'abandon.

### Écritures SQLite depuis les fils de fond

Un service qui lit puis écrit après qu'une autre session a écrit (démarrage,
redémarrage) obtient « database is locked » en mode WAL. Ces services font
`session.rollback()` avant d'écrire leur événement. Depuis, le moteur s'en charge pour
toutes les écritures ([ADR 0006](0006-sqlite-et-migrations.md)).

## Options écartées

- **Relances illimitées** : un serveur qui plante au démarrage tournerait en
  boucle et remplirait le journal.
- **Redémarrage quotidien même serveur arrêté** : démarrer un serveur que
  l'utilisateur a arrêté irait contre son choix.
- **Rattraper une heure manquée** : redémarrer au réveil du PC surprendrait
  les joueurs connectés, sans compte à rebours.
- **Sauvegarde avant chaque redémarrage** : écarté au questionnaire ; les
  sauvegardes automatiques couvrent ce besoin.
- **Démarrer tous les serveurs en même temps** : pic de mémoire et de disque.
- **Distinguer un serveur tué d'un plantage** : Windows ne donne pas
  l'information de façon fiable.

## Conséquences

- Les trois options ne fonctionnent que pendant que MineControl est ouvert.
- Un serveur tué à la main alors que la relance est active redémarre ; il
  faut désactiver l'option ou l'arrêter par le bouton.
- L'heure du redémarrage suit l'horloge du PC, changements d'heure compris.
- Les messages du compte à rebours sont en français, dans le chat de tous
  les joueurs.
