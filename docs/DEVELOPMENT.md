# MineControl – Développement

## Prérequis (Windows 11)

| Outil | Version | Installation |
|---|---|---|
| uv | ≥ 0.13 | `winget install astral-sh.uv` (installe aussi Python 3.12 pour le projet) |
| Node.js | ≥ 24.11 | `winget install OpenJS.NodeJS.LTS` |
| Git | récent | `winget install Git.Git` |

Les scripts sont en `.cmd` : ils ne dépendent pas de la politique d'exécution
PowerShell. Si `npm` est bloqué dans PowerShell (`npm.ps1`), utilisez `npm.cmd`
ou l'invite de commandes.

## Lancer

| Commande | Usage |
|---|---|
| `scripts\preview.cmd` | essai de la version compilée dans `%LOCALAPPDATA%\MineControl-preview` sur le port 8791 |
| `start.cmd` | construit l’interface et ouvre le navigateur avec le profil de test, port 8791 par défaut |
| `scripts\app.cmd` | même profil dans une fenêtre de test, sans réglage du démarrage avec Windows |
| `scripts\dev.cmd` | développement : backend avec rechargement automatique (fenêtre séparée) et Vite sur http://127.0.0.1:5173 |

`dev.cmd` utilise `%LOCALAPPDATA%\MineControl-dev` pour ne pas toucher aux
données réelles.

Les lanceurs depuis les sources protègent le dossier standard de la version installée.
`start.cmd`, `scripts\app.cmd` et `scripts\dev.cmd` respectent un autre chemin explicite
dans `MINECONTROL_DATA_DIR`. Utilisez `scripts\preview.cmd` pour imposer le dossier
d’essai et le port 8791. Si vous lancez directement `uv run minecontrol`, définissez
un répertoire de test avant le lancement. Les valeurs ci-dessous sont celles du
backend sans script.

### Configuration (variables d'environnement)

| Variable | Défaut |
|---|---|
| `MINECONTROL_DATA_DIR` | `%LOCALAPPDATA%\MineControl` (chemin absolu avec lecteur, pas de partage réseau) |
| `MINECONTROL_PORT` | `8000` (`--port` en ligne de commande est prioritaire) |
| `MINECONTROL_DEV_FRONTEND_PORT` | `5173` (doit correspondre au port de Vite) |
| `MINECONTROL_FRONTEND_DIR` | `frontend\dist` du dépôt |
| `MINECONTROL_NO_BROWSER` | défini : `start.cmd` n'ouvre pas le navigateur |

## Vérifications

Le workflow Windows démarre automatiquement sur un push vers `main` et
sur une pull request. Pour tester une branche sans pull request, utilisez
`workflow_dispatch` une fois la configuration disponible sur la branche par défaut.

Ce sont celles de la CI, à lancer avant chaque commit :

```bat
cd backend
uv run ruff check & uv run ruff format --check & uv run mypy & uv run pytest

cd ..\frontend
npm run typecheck & npm run lint & npm run check:contrast & npm run build
npm test
npm run test:e2e
```

- `pytest` traite tout avertissement comme une erreur.
- `npm test` lance Vitest sur les fichiers `src/**/*.test.ts`, placés à côté du
  code testé. Il est réservé à la logique pure (calculs, validations, formats),
  sans page ni backend. Ce qui passe par l'interface se teste avec Playwright.
- `test:e2e` construit l'interface puis lance le vrai backend sur le port 8790,
  avec un dossier de données jetable dans `node_modules\.tmp\e2e-data`.
  La première fois, installez le navigateur : `npx playwright install chromium`.
  Cette base reste vide de serveurs : les états « avec données » (serveurs,
  créations, démarrages, orphelins…) sont testés en interceptant les réponses
  (`page.route`), uniquement dans les tests. Le catalogue et Java le sont
  aussi : aucun test (pytest ou Playwright) n'utilise Internet, n'installe
  de vrai Java ni ne lance de vrai Minecraft. Côté backend :
  - Mojang, Paper, Adoptium et GitHub sont simulés avec `httpx2.MockTransport` ;
  - la détection de Java reçoit un faux environnement ;
  - les serveurs sont joués par `tests/fake_minecraft.py`, un faux serveur
    Python lancé à la place de Java. Il affiche `Done (…)!`, obéit à `stop`,
    répond `Received: <ligne>` aux autres commandes (sauf `fake-join <nom>` et
    `fake-leave <nom>`, qui simulent l'arrivée et le départ d'un joueur),
    répond à `tps` et `tick query` comme Paper et Vanilla et, selon
    `fake-mode.txt`, peut planter, ignorer `stop`, être lent ou ne pas
    répondre au TPS (`no-tps`).
  - côté Playwright, la WebSocket de la console est simulée avec
    `page.routeWebSocket`.
- **Fonctions partagées des tests** : elles vivent dans `backend/tests/support/` (`servers.py`, `processes.py`, `mods.py`…).
  Un fichier de test n'importe jamais depuis un autre, `test_support.py` le vérifie. Une fixture s'importe par son nom :
  `from support.servers import setup as setup`.
- **Serveurs de mini-jeux dans les tests** : la fixture `small` remplace l'archive livrée (10 600 fichiers) par une petite, de
  deux cents fichiers. À utiliser par défaut. Quatre tests de `test_minigames_create.py` gardent la vraie : création, mise à
  jour et retour en arrière, mise à jour ratée, transfert. Ceux qui lisent le contenu des jeux passent par
  `support/minigames_pack.py`, qui ouvre toujours la vraie.
- **Essais manuels avec un vrai serveur** : utilisez un `MINECONTROL_DATA_DIR`
  jetable et ajoutez `server-ip=127.0.0.1` dans son `server.properties`, pour
  que Java n'écoute pas sur le réseau (pas de fenêtre du pare-feu). Accepter
  l'EULA reste une décision personnelle : elle n'est jamais automatisée.
- **CI** (`.github/workflows/ci.yml`, sur `windows-latest`) : trois jobs.
  **backend** et **frontend** passent les vérifications ci-dessus (contrastes
  compris), et **frontend** contrôle aussi que les types de l'API sont à jour. **e2e** lance
  les tests Playwright ; son rapport est conservé en artefact.

## Tâches courantes

### Contrôles avant un commit

Une fois par copie du dépôt :

```bat
git config core.hooksPath .githooks
```

Git lance alors `.githooks/check_commit.py` à chaque commit et à chaque fusion, quel que soit l'outil. En moins de deux secondes, il refuse
une autre identité que celle du projet, un secret, une donnée personnelle, un chemin d'ordinateur, un plugin `.jar`, du Python refusé
par Ruff, une archive des mini-jeux qui ne correspond pas à ses sources, et un sujet sans `[skip ci]`. Une fausse alerte se lève en
finissant la ligne par `commit-check: allow`. Le contrôle lit ce qui est préparé dans Git (`git add`), pas ce
qui est sur le disque. Les constructions et les suites complètes se lancent avant une fusion, pas ici.

### Scripts de `tools/dev/`

Chaque script explique ses options en tête de fichier.

| Script | Ce qu'il fait |
|---|---|
| `suite.py` | tous les tests du backend en dix processus, cinq à la fois (environ 6 minutes) ; `suite.py minigames` pour une partie |
| `archive.py` | ce qu'un changement a fait à l'archive des mini-jeux et au pack de textures, et la taille de l'archive |
| `catalogue.py` | copie le générateur à part avec de faux jeux et de fausses cartes, pour voir ce qui céderait à 50 ou 100 jeux |
| `fenetre.py` | dessine une fenêtre des mini-jeux comme le jeu la montrerait, à l'échelle voulue, avec ou sans le pack |
| `objets.py` | relit dans le jeu les modèles des objets qui servent d'icônes, pour le pack |
| `server.py` | garde un serveur d'essai ouvert, lui parle, montre une fenêtre ou les listes affichées |
| `package.py` | vérifie que le paquet Linux contient bien les fichiers du dossier |
| `shape.py` | taille du code, fonctions les plus longues, imports en cercle |
| `planche.py` | dessine les fenêtres des mini-jeux sur une planche, depuis les sources, en une demi-minute |
| `furniture.py` | le mobilier de l'imposteur |
| `context.py` | ce que pèse une session neuve de Claude Code |

### Tester sous Linux (ADR 0065)

La CI ne tourne que sous Windows. Après un changement qui touche aux processus, aux
fichiers ou à Java, lancer la suite dans un conteneur Debian :

```sh
git ls-files -co --exclude-standard | tar cf - -T - > src.tar
# image python:3.12-slim-trixie + uv, src.tar extrait, utilisateur ordinaire, puis dans backend/ :
uv sync --frozen
.venv/bin/pytest --ignore-glob='*test_desktop_*' --ignore=tests/unit/test_build_installer.py
```

Le paquet se fabrique avec `scripts\build-linux.cmd` (dans `dist/`).

### Changer un mini-jeu (ADR 0105)

Après un changement dans `tools/minigames/`, faire jouer les robots sur un serveur d'essai, au moins dans les jeux touchés :

```powershell
backend\.venv\Scripts\python -X utf8 tools\robots\campaign.py --data C:\essais\profil --server <identifiant> --arenas rush,rush_s2
```

Sans `--arenas`, les 59 arènes sont jouées en une demi-heure environ. Un nouveau jeu a besoin d'une fiche, sinon les tests du
backend échouent. Tout est expliqué dans [tools/robots/README.md](../tools/robots/README.md).

### Modifier l'API

1. Écrire le schéma dans `backend/src/minecontrol/schemas/`, la logique dans
   `services/` et la route dans `api/v1/`, avec ses tests.
2. Régénérer les types du frontend : `cd frontend && npm run api:types`, puis
   commiter `src/api/schema.ts` (la CI vérifie qu'il est à jour).
3. Pour une erreur métier, lever dans le service une `ServiceError`
   (`NotFoundError`, `ConflictError` ou `RuleViolationError`) avec un code
   stable : l'API la traduit en 404, 409 ou 422. `ApiError` reste réservé aux
   erreurs propres à la couche HTTP.
4. Dans les tests, les fixtures `engine` et `session` (`tests/conftest.py`)
   donnent une base migrée jetable.

### Modifier le schéma de la base

1. Ajouter ou modifier les modèles (hériter de `minecontrol.db.base.Base`).
2. Générer la migration sur un dossier jetable :
   ```bat
   cd backend
   set MINECONTROL_DATA_DIR=%TEMP%\mc-migration
   uv run alembic upgrade head
   uv run alembic revision --autogenerate -m "add servers table"
   ```
3. Relire la migration générée : SQLite modifie les tables en mode « batch »
   (recréation de la table).
4. L'application l'applique toute seule au démarrage suivant, après une copie
   de la base.
5. `test_migration_matches_models` échoue si la migration ne correspond plus
   aux modèles ; les contraintes `CHECK` se testent à part.

### Changer une couleur ou en ajouter une

1. Modifier ou ajouter la variable dans `frontend/src/index.css` (et son
   `--color-…` dans `@theme inline` si une classe Tailwind doit l'utiliser).
2. Ajouter chaque usage dans `frontend/scripts/contrast-pairs.json` :
   `["usage", "couleur", ["fond", "calque/10"], 4.5]` (3 pour un contour ou le
   focus).
3. `npm run check:contrast` : chaque couple doit passer son seuil.
4. Vérifier le rendu dans la vitrine : `scripts\dev.cmd`, puis
   `http://127.0.0.1:5173/design` (absente de la compilation de production).

### Ajouter un composant shadcn

```bat
cd frontend
npx shadcn@4.24.1 add <composant> -y
```

La CLI shadcn 4.24 se trompe sur ce projet : elle importe `cn` depuis un paquet
`cn` et l'installe. Après chaque ajout :
- remplacer `from "cn"` par `from "@/lib/utils"` dans `src/components/ui/` ;
- lancer `npm uninstall cn`.

### Ajouter une dépendance

- Backend : `uv add "paquet>=x.y.z,<x.(y+1)"` (bornes strictes), puis commiter
  `uv.lock`.
- Frontend : `npm install paquet@x.y.z` (versions exactes grâce à `.npmrc`),
  puis commiter `package-lock.json`.
- TypeScript reste en 6.0.x, car typescript-eslint ne supporte pas TS 7
  ([ADR 0004](adr/0004-outillage-et-dependances.md)).

### Modifier le README

`README.md` est la page en français, celle que le dépôt affiche, et
`README.en.md` la même en anglais : les changer ensemble.

Les images de `docs/readme/` sont dessinées par `tools/readme` : changer le texte
dans `tools/readme/texts.py`, puis relancer la commande de
[sa notice](../tools/readme/README.md). Elle signale toute image oubliée dans
`README.md` ou `README.en.md`, et tout texte alternatif différent de ce qui est
dessiné. `test_readme.py` vérifie que chaque lien mène quelque part.

## Conventions

- **Python** : annotations partout (mypy strict), ruff, `pathlib`, aucune
  commande shell construite par concaténation.
- **TypeScript** : mode strict (y compris `noUncheckedIndexedAccess` et
  `exactOptionalPropertyTypes`), typescript-eslint strict, petits composants.
  L'interface est en français. Le projet n'utilise pas Prettier.
- **Git** : une branche par phase (`phase-N/<sujet>`), un commit par étape au
  format Conventional Commits (`feat(backend): …`). Pas de fusion dans `main`
  sans revue.

## Dépannage

| Symptôme | Cause / solution |
|---|---|
| `Invalid MineControl configuration` au démarrage | variable `MINECONTROL_*` invalide : le message nomme la variable |
| Le démarrage échoue sur `newer version of MineControl` | la base vient d'une version plus récente : mettre à jour MineControl ou utiliser un autre `MINECONTROL_DATA_DIR` |
| `test:e2e` : « Process from config.webServer was not able to start » | `uv` absent du `PATH` du terminal : ouvrir un nouveau terminal ou ajouter uv au `PATH` |
| « La source distante (Mojang, Paper, Adoptium, Modrinth ou Hangar) est injoignable » | pas d'accès Internet ; pour le catalogue Mojang et Paper, la dernière copie de `cache\` est utilisée ensuite, la recherche de plugins n'a pas de copie |
| Installation de Java, d'un serveur ou d'un plugin en échec : « ne correspond pas à l'empreinte publiée » | téléchargement corrompu (proxy, antivirus) : relancer ; rien n'a été installé |
| Installation de Java en échec : « Espace disque insuffisant » | il faut environ 4 fois la taille du paquet sur le disque du dossier de données |
| Suppression de Java refusée (« en cours d'utilisation ») | un processus utilise ce Java : l'arrêter, puis réessayer |
| Dossiers `.staging-*`, `.trash-*` ou `.downloads` dans `runtimes\` | restes d'une installation interrompue : supprimés au démarrage suivant |
| Création refusée : « Paper n'a pas de build stable » | cette version n'a que des builds expérimentaux : choisir Vanilla ou une autre version |
| Démarrage refusé (« EULA », « Java », « mémoire », « port ») | le message dit quoi faire : accepter l'EULA sur la carte, installer le Java depuis la page Java, libérer de la mémoire, changer de port ou arrêter le programme qui l'occupe |
| Un serveur reste « Arrêt… » | il sauvegarde le monde ; après 60 s, « Forcer l'arrêt » est proposé (confirmation par le nom) |
| Serveur « Orphelin » au démarrage de MineControl | il tournait encore après un arrêt inattendu : l'arrêter depuis sa carte (normalement par MSMP en 1.21.9+, sinon arrêt forcé) |
| Fenêtre « Alerte de sécurité Windows » pour Java | refuser pour jouer seul sur ce PC, autoriser les réseaux privés pour le réseau local ; voir « Jouer depuis un autre appareil » sur la page Serveurs |
| La console reste sur « Reconnexion… » | le backend est arrêté ou redémarre : elle reprend seule là où elle s'était arrêtée |
| La console montre « Dernière exécution, lue dans logs/latest.log » | le serveur n'a pas tourné depuis le lancement de MineControl : c'est la fin de son dernier journal |
| Joueurs marqués « estimé » | serveur avant 1.21.9 (pas de MSMP) : nombre compté d'après la console, exact seulement si MineControl a lancé le serveur avant l'arrivée des joueurs |
| Mémoire du serveur au-dessus du « Maximum de Java » | normal : le maximum ne compte que le tas ; le processus Java utilise aussi de la mémoire hors du tas |
| « RPC Connection … Management connection opened » dans la console | la connexion MSMP de MineControl, ouverte une fois par exécution pour compter les joueurs |
| TPS « Non disponible » | pas encore mesuré par MineControl ([ADR 0016](adr/0016-monitoring-des-serveurs.md)) |
| Action sur un joueur « envoyée » mais pas « enregistrée » | le serveur ne l'a pas appliquée dans les 3 s : joueur inconnu, version qui n'enregistre pas la whitelist, serveur occupé ; la console du serveur dit pourquoi ([ADR 0017](adr/0017-gestion-des-joueurs.md)) |
| Listes des joueurs non modifiables | le serveur est arrêté : c'est lui qui vérifie et enregistre les changements ; le démarrer |
| « Fichiers illisibles : ops.json » (ou un autre) | fichier abîmé ou de plus de 5 Mio : le corriger ou le supprimer, serveur arrêté ; les autres listes restent affichées |
| Sauvegarde en échec : « Le serveur n'a pas confirmé l'enregistrement » | le serveur n'a pas écrit « Saved the game » en 120 s (très gros monde, serveur bloqué, plugin qui change les messages) : voir sa console ; `save-on` a été renvoyé ([ADR 0018](adr/0018-sauvegardes.md)) |
| Sauvegarde refusée ou en échec : « Pas assez d'espace libre » | il faut au moins la taille du dossier du serveur, plus 100 Mo, sur le disque du dossier de données |
| Démarrage refusé : « Une sauvegarde … est déjà en cours » | attendre la fin de la sauvegarde ou de la restauration (progression dans la section Sauvegardes) |
| Restauration refusée : « archive abîmée ou modifiée » | le `.zip` ne correspond plus à son sha256 : utiliser une autre sauvegarde |
| Pas de sauvegarde automatique | elles n'ont lieu que si le serveur a tourné depuis la dernière sauvegarde, et pendant que MineControl est ouvert |
| Dossiers `.restore-*` dans `servers\` | restes d'une restauration interrompue : supprimés au démarrage suivant |
| Réglages : « Démarrez le serveur une fois » | Minecraft n'a pas encore écrit ses clés : elles apparaissent après le premier démarrage ([ADR 0019](adr/0019-configuration-et-fichiers.md)) |
| Réglage ou fichier modifié sans effet | les changements sont pris en compte au prochain démarrage du serveur ; un plugin peut aussi réécrire sa configuration en s'arrêtant |
| Enregistrement refusé : « Le serveur démarre et réécrit ses réglages » | attendre qu'il soit prêt, puis enregistrer |
| « Le serveur est en marche et écrit ses mondes » | les mondes ne se modifient que serveur arrêté |
| « Le fichier a changé depuis son ouverture » | le serveur ou un autre programme l'a modifié : « Recharger », puis refaire le changement |
| « Ce fichier est utilisé par un autre programme » | fichier ouvert par le serveur (jar d'un plugin chargé, `session.lock`) ou par un éditeur : l'arrêter ou le fermer |
| Section Plugins : « Les plugins demandent un serveur Paper » | un serveur Vanilla ne charge pas de plugins : créer un serveur Paper ([ADR 0020](adr/0020-plugins-paper.md)) |
| Plugin « Hébergée ailleurs, non vérifiable » | la version n'est pas sur Modrinth ni sur Hangar, donc sans empreinte : MineControl ne l'installe pas ; l'installer à la main si on fait confiance à son auteur |
| Recherche : « Hangar ne répond pas pour l'instant » | une source est en panne ou limite les requêtes : les résultats de l'autre restent affichés ; réessayer plus tard |
| Plugin installé ou mis à jour sans effet | il n'est chargé qu'au prochain démarrage du serveur ; vérifier aussi les dépendances signalées en orange |
| Mise à jour d'un plugin refusée : fichier utilisé | le serveur en marche a chargé le jar : l'arrêter, mettre à jour, redémarrer |
| « Ce plugin a été ajouté à la main » | MineControl ne met à jour que les plugins qu'il a installés : le supprimer puis l'installer depuis le catalogue |
| Un serveur ne démarre plus après le passage en options Java « Optimisées » | une option n'est pas acceptée par ce Java : voir la fin de la console, repasser en « Standard » dans Réglages > Configuration (serveur arrêté) et le signaler ([ADR 0021](adr/0021-diagnostic-et-performances.md)) |
| TPS : « Le serveur n'a pas répondu à temps » | réponse à `tps` ou `tick query` absente en 3 s (serveur très chargé, plugin qui change la commande) : voir la console, réessayer |
| TPS : « Cette version de Minecraft ne sait pas donner son TPS » | Vanilla avant 1.20.3 : la commande `/tick` n'existe pas encore |
| Le diagnostic ne trouve aucune cause | seules les causes connues sont reconnues ; la fin de la console et le rapport de `crash-reports/` donnent le détail |
| Commande refusée : « Console indisponible » | serveur orphelin : MineControl n'a pas son entrée standard ; l'arrêter puis le redémarrer |
| Dossiers `.trash-*` dans `servers\` | restes d'une suppression interrompue : supprimés au démarrage suivant |
| Catalogue à forcer | bouton « Actualiser », ou supprimer les fichiers de `cache\` (ils sont régénérés) |
| Mise à jour de la base en échec | rien n'est appliqué ; une copie se trouve dans `database\pre-migration\` |
| 403 `origin_not_allowed` en développement | Vite n'est pas sur le port attendu : vérifier `MINECONTROL_DEV_FRONTEND_PORT` |
| Port déjà utilisé ou interdit | `netsh int ipv4 show excludedportrange protocol=tcp`, puis choisir un autre `MINECONTROL_PORT` |
