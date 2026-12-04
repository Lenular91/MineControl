# 0010 – Processus Java sous Windows

- **Statut** : proposée, à valider par un prototype jetable avant la phase 7 —
  2026-12-04

## Contexte

Sur Windows :
- `Popen.terminate()` tue brutalement le processus ;
- uvicorn `--reload` envoie un Ctrl+C à toute la console ;
- la boucle d'événements utilisée avec `--reload` ne permet pas
  `asyncio.create_subprocess_exec`.

## Décision proposée

- Lancer Java avec `subprocess.Popen`, en liste d'arguments sans shell, avec
  `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW` et
  `-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8`.
- Lire la sortie dans des threads dédiés, puis la relayer vers asyncio et les
  WebSockets.
- Arrêter le serveur en envoyant `stop` sur son entrée standard, avec un délai
  d'attente. L'arrêt forcé n'est utilisé qu'en dernier recours, après
  confirmation.
- Enregistrer le PID et l'heure de création pour détecter les orphelins
  ([ADR 0002](0002-cycle-de-vie-des-serveurs.md)).
- Étudier le protocole de gestion de serveur Minecraft (JSON-RPC sur WebSocket,
  depuis 1.21.9) comme canal complémentaire.

## Conséquences

Le prototype doit valider : l'arrêt propre, l'insensibilité au rechargement de
uvicorn, l'encodage, la détection d'orphelins et le comportement quand un
fichier est verrouillé.
