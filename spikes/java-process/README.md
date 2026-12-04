# Prototype jetable : processus Java sous Windows

> Code jetable, sur la branche `spike/java-process`, à ne pas fusionner. Il sert
> à valider l'[ADR 0010](../../docs/adr/0010-processus-java-sous-windows.md) ;
> le code de production sera réécrit proprement, avec ses tests, en phase 7.

Conditions : Windows 11 (build 26300), Minecraft vanilla **26.3** (jar officiel,
sha1 vérifié), **Temurin JRE 25.0.5** portable (API Adoptium, sha256 vérifié),
Python 3.12. L'utilisateur a accepté l'EULA pour ce test. Le serveur écoute
uniquement sur 127.0.0.1.

| Script | Question |
|---|---|
| `fetch.py` | téléchargement vérifié de Java et du serveur |
| `server_process.py` | conception candidate (`Popen`, thread de lecture, `stop` sur l'entrée standard, identité PID + heure de création) |
| `exp_basic.py` | démarrage, UTF-8, verrous de fichiers, sauvegarde, arrêt propre |
| `exp_ctrlc.py` | un Ctrl+C dans la console (celui que déclenche uvicorn `--reload`) atteint-il Java ? |
| `exp_reload.py` + `spike_app.py` | vrai `uvicorn --reload` qui possède un serveur |
| `exp_msmp.py` | détection d'un orphelin et arrêt par le protocole de gestion (MSMP) |
| `exp_crash.py` | plantage du backend ; authentification MSMP |

## Résultats

| Sujet | Mesure |
|---|---|
| Démarrage (création du monde) | prêt en **10,3 s** (ligne `Done (…)!`) |
| Arrêt par `stop` sur l'entrée standard | code **0** en **2,5 s**, joueurs, mondes et chunks sauvegardés |
| UTF-8 (`say é € ü ß 漢字 🎮`) | correct dans les deux sens, en sortie standard comme dans `logs/latest.log` |
| Ctrl+C dans la console, **sans** options d'isolation | Java **tué immédiatement** (code 130), **sans sauvegarde** |
| Ctrl+C dans la console, **avec** `CREATE_NEW_PROCESS_GROUP \| CREATE_NO_WINDOW` | Java **intact** |
| `uvicorn --reload`, arrêt prévu au shutdown (ADR 0002) | au rechargement : `stop`, code 0 en 2,6 s, puis le nouveau processus relance un serveur |
| Plantage du backend (`os._exit`) | le serveur **survit** (entrée standard fermée) : il devient orphelin |
| Détection de l'orphelin | PID + heure de création : trouvé ; une heure de création différente est rejetée |
| Arrêt de l'orphelin par MSMP (`minecraft:server/stop`) | **arrêt propre en 2,5 s**, monde sauvegardé |
| Authentification MSMP | sans secret ou avec un mauvais secret : **401** ; avec le bon secret : OK |
| Supprimer `session.lock` pendant que le serveur tourne | **autorisé** : ce verrou ne protège rien |
| Renommer `world/` pendant que le serveur tourne | refusé, **WinError 5** (et non 32) |
| Copier `world/` pendant que le serveur tourne | possible ; pour une copie cohérente : `save-off`, `save-all flush`, copie, `save-on` |

MSMP expose 89 méthodes, dont `server/status`, `save`, `stop` et
`system_message`, ainsi que des notifications : `server/started`, `stopping`,
`saved`, etc.

## Conséquences pour la phase 7

1. **Options d'isolation obligatoires** à chaque lancement de Java. Sans elles,
   un rechargement de uvicorn ou un Ctrl+C détruit le serveur sans sauvegarde.
2. **ADR 0002 confirmé** : l'arrêt dans le `lifespan` fonctionne, y compris au
   rechargement en développement. Effet de bord : en développement, chaque
   rechargement redémarre les serveurs.
3. **Orphelins** : après un plantage, le serveur continue. On l'identifie par
   PID + heure de création, et on vérifie que sa ligne de commande contient bien
   le jar (le PID du parent n'est pas fiable).
4. **MSMP comme canal de contrôle** (Minecraft 1.21.9 et plus), à activer par
   MineControl :
   - `management-server-host=127.0.0.1` ;
   - un secret aléatoire de 40 caractères, propre à chaque serveur ;
   - TLS désactivé puisque tout reste local.

   C'est le seul moyen d'arrêter proprement un orphelin, dont l'entrée standard
   est perdue. Avant 1.21.9, il faudra un autre moyen (RCON local avec mot de
   passe aléatoire, **non testé**). Sinon, arrêt forcé avec confirmation.
5. **Le verrou de fichier n'est pas une protection** : MineControl doit interdire
   lui-même les opérations destructrices sur un serveur en marche, et gérer
   `WinError 5` comme `WinError 32`.
6. Les sauvegardes à chaud passent par `save-off` / `save-all flush` /
   `save-on`.

## Non couvert

- Versions anciennes (Java 8 ; pas de MSMP ; comportement de la console).
- RCON, le chemin d'arrêt forcé, plusieurs serveurs en parallèle, la stabilité
  sur de longues durées.
- L'invite du pare-feu Windows : le serveur n'écoutait que sur 127.0.0.1.
- L'utilité réelle de chaque option `-D…encoding` prise isolément.
