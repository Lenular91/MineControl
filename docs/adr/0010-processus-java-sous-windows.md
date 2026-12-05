# 0010 – Processus Java sous Windows

- **Statut** : acceptée, implémentée (phase 7) — 2026-12-04 (validée par le
  [prototype](https://github.com/Lenular91/MineControl/blob/spike/java-process/spikes/java-process/README.md) de la branche `spike/java-process`)
- **Précisée par** : [ADR 0014](0014-creation-et-cycle-de-vie-des-serveurs.md)
  (orphelins sans MSMP : arrêt forcé confirmé, pas de RCON) et
  [ADR 0015](0015-console-temps-reel.md) (console en temps réel : sortie,
  commandes et historique) et [ADR 0016](0016-monitoring-des-serveurs.md)
  (mesures des processus, joueurs par MSMP)

## Contexte

Sur Windows :
- `Popen.terminate()` tue brutalement le processus ;
- uvicorn `--reload` envoie un Ctrl+C à toute la console ;
- la boucle d'événements utilisée avec `--reload` ne permet pas
  `asyncio.create_subprocess_exec`.

Mesures du prototype (Minecraft 26.3, Java 25) :
- sans isolation, un Ctrl+C tue Java instantanément, sans sauvegarde ;
- un serveur survit au plantage du backend ;
- MSMP permet d'arrêter proprement un serveur orphelin.

## Décision

- **Lancement** : `subprocess.Popen` avec une liste d'arguments, sans shell,
  avec `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW` (obligatoire) et
  `-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8
  -Dstdin.encoding=UTF-8`.
- **Sortie** : lue dans des threads dédiés, puis relayée vers asyncio et les
  WebSockets ; disponibilité détectée par la ligne `Done (…)!`.
- **Arrêt normal** : envoyer `stop` sur l'entrée standard, avec un délai
  d'attente. L'arrêt forcé n'arrive qu'en dernier recours, après confirmation.
- **Contrôle complémentaire** (Minecraft 1.21.9 et plus) : MSMP, sur
  127.0.0.1, avec un secret aléatoire par serveur et TLS désactivé (tout reste
  local). C'est le seul moyen d'arrêter proprement un orphelin.
- **Identité d'un processus** : PID, heure de création et ligne de commande
  contenant le jar, enregistrés pour détecter les orphelins
  ([ADR 0002](0002-cycle-de-vie-des-serveurs.md)).
- **Fichiers** : MineControl interdit lui-même les opérations destructrices sur
  un serveur en marche, car `session.lock` peut être supprimé sans erreur. Il
  traite `WinError 5` et `WinError 32` comme « fichier occupé ».
- **Sauvegardes à chaud** : `save-off`, `save-all flush`, copie, `save-on`.

## Conséquences

- En développement, chaque rechargement de uvicorn arrête puis relance les
  serveurs. C'est acceptable et ça évite les orphelins.
- Avant Minecraft 1.21.9 (pas de MSMP), il faudra une autre solution pour
  arrêter proprement un orphelin, sans doute RCON local. À étudier en phase 7.
