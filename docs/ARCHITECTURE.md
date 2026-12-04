# MineControl – Architecture

Application web locale, mono-utilisateur, pour Windows 11. Un seul processus
backend (FastAPI) sert l'API, les WebSockets et l'interface compilée sur
`http://127.0.0.1:8000`. Les serveurs Minecraft seront des processus Java natifs
pilotés par ce backend.

```text
Navigateur ──HTTP/WS──▶ LocalOnlyMiddleware ─▶ Routes /api/v1 ─▶ Services ─▶ psutil, SQLite, Mojang/Paper/Adoptium (HTTPS),
 (React)                (Host + Origin)        (FastAPI)          (métier)    processus Java (à venir)
                                            └▶ Interface compilée (frontend/dist)
```

Les décisions structurantes sont dans [docs/adr/](adr/README.md).

## Dépôt

```text
backend/                     Python 3.12, géré par uv
  src/minecontrol/
    __main__.py              point d'entrée : 127.0.0.1 uniquement, 1 worker
    main.py                  create_app() + lifespan (démarrage / arrêt)
    core/config.py           Settings (variables MINECONTROL_*)
    core/paths.py            DataLayout, resolve_within (anti-traversée)
    api/security.py          LocalOnlyMiddleware (Host, Origin)
    api/errors.py            format d'erreur unique
    api/frontend.py          service de frontend/dist (routes React)
    api/v1/                  routes REST
    schemas/                 contrats Pydantic de l'API
    services/                logique métier (indépendante de HTTP)
    db/                      moteur SQLite, Base ORM, migrations Alembic
    openapi.py               export du schéma OpenAPI (types frontend)
  tests/unit/                pytest
frontend/                    React 19, TypeScript 6 strict, Vite 8
  src/api/                   client HTTP, hooks TanStack Query, schema.ts (généré)
  src/components/            ui/ (shadcn), layout/, states/ (vide, erreur)
  src/features/              une page fonctionnelle par dossier
  e2e/                       tests Playwright
scripts/                     dev.cmd et utilitaires
start.cmd                    lancement utilisateur
```

## Backend

- **Couches** : les routes valident (Pydantic) et délèguent ; les services
  portent la logique et ne connaissent pas HTTP ; les schémas d'API, les modèles
  ORM et les services restent séparés.
- **Démarrage** (`lifespan`) : création de l'arborescence de données, mise à jour
  du schéma de base, ouverture de la base, initialisation des services. À
  l'arrêt : fermeture de la base ; c'est aussi là que les serveurs Minecraft
  seront arrêtés proprement ([ADR 0002](adr/0002-cycle-de-vie-des-serveurs.md)).
- **Un seul worker** : les processus Minecraft actifs sont suivis en mémoire.
- **Format d'erreur unique** pour toute réponse en erreur :
  `{"error": {"code": "not_found", "message": "…", "details": []}}`.
  `code` est stable (utilisé par le frontend), `message` est lisible. Les
  exceptions inattendues renvoient un 500 générique sans détail interne.
- **Erreurs métier** : les services lèvent `ServiceError` (`services/errors.py`)
  sans connaître HTTP ; l'API traduit `NotFoundError` en 404, `ConflictError`
  en 409, `RuleViolationError` en 422 et `UnavailableError` (source externe
  injoignable sans cache) en 503.
- **Routes actuelles** :

| Route | Rôle |
|---|---|
| `GET /api/v1/health` | état du backend, version, durée de fonctionnement, état et révision de la base ; `status` vaut `degraded` si un composant échoue |
| `GET /api/v1/system` | OS, CPU, mémoire, disque du dossier de données (mesures psutil) |
| `GET /api/v1/servers` | serveurs configurés, leur nombre et combien tournent |
| `GET /api/v1/servers/{id}` | un serveur (404 `server_not_found`) ; le secret MSMP n'est jamais exposé |
| `GET /api/v1/events?limit=&server_id=` | événements récents, du plus récent au plus ancien (20 par défaut, 200 au plus) |
| `GET /api/v1/catalog/versions` | versions Minecraft avec serveur ; filtres `channel`, `historical`, `paper_only`, `search` ; `refresh` ignore le cache |
| `GET /api/v1/catalog/versions/{id}` | Java requis et Java utilisé (installé ou non), serveurs Vanilla et Paper (dernier build stable), avertissements |
| `GET /api/v1/java` | Java installés par MineControl, LTS installables, Java détectés sur la machine, installations récentes |
| `POST /api/v1/java/installs` | installe en arrière-plan le JRE Temurin d'une LTS (202 ; 422 `java_not_lts`) |
| `GET`, `DELETE /api/v1/java/installs/{id}` | progression d'une installation ; annulation |
| `DELETE /api/v1/java/runtimes/{id}?confirm={id}` | supprime un Java géré (204 ; 422 `confirmation_mismatch`, 409 `runtime_in_use`) |
| `GET /docs`, `/openapi.json` | documentation de l'API |
| `GET /*` | interface compilée (si `frontend/dist` existe) |

## Base de données

SQLite via SQLAlchemy 2.1 en mode synchrone (pool de threads), migrations
Alembic appliquées au démarrage avec copie préalable
([ADR 0006](adr/0006-sqlite-et-migrations.md)). Réglages de chaque connexion :
WAL, `foreign_keys`, `busy_timeout` 5 s, transactions réelles (y compris pour
les créations et modifications de tables).

Tables (révision `0002`, [ADR 0011](adr/0011-modele-de-donnees-des-serveurs.md)) :

| Table | Contenu |
|---|---|
| `servers` | configuration d'un serveur ; nom unique sans casse, port unique |
| `server_runs` | une ligne par exécution (PID, heure de création du processus, fin, raison) ; une seule ouverte par serveur |
| `events` | journal des événements ; conservé quand le serveur est supprimé |

Les dates sont stockées en UTC (`db/types.py`). Les contraintes de la base
doublent les règles vérifiées par `ServerService` et `EventService`.

## Catalogue des versions

([ADR 0009](adr/0009-catalogue-des-versions.md), [ADR 0012](adr/0012-sources-et-cache-du-catalogue.md))

| Module | Rôle |
|---|---|
| `services/remote.py` | téléchargement JSON : HTTPS vers les hôtes officiels, `User-Agent` identifié, limite de taille, sha1, cache disque, repli hors ligne |
| `services/catalog.py` | manifeste Mojang : versions avec serveur, release ou snapshot, historique, Log4Shell, Java requis |
| `services/paper.py` | Paper (Fill v3) : versions couvertes, support, dernier build stable et son sha256 |

Le client HTTP est créé au démarrage et fermé à l'arrêt. Les routes du
catalogue sont synchrones (pool de threads) car elles peuvent attendre le
réseau. Si Paper échoue, le catalogue Mojang reste servi avec une
disponibilité Paper « inconnue ».

## Java

([ADR 0008](adr/0008-java-adoptium.md), [ADR 0013](adr/0013-environnements-java-geres.md))

| Module | Rôle |
|---|---|
| `services/java_detection.py` | Java déjà installés (`JAVA_HOME`, `PATH`, registre, dossiers d'installation), lus dans leur fichier `release` sans les exécuter ; pour information |
| `services/adoptium.py` | API Adoptium : LTS disponibles, dernier JRE Temurin Windows `.zip` et son sha256 |
| `services/java_runtimes.py` | `RuntimeStore` : Java gérés dans `runtimes/<id>/` (+ `minecontrol-runtime.json`) ; installation vérifiée et atomique, suppression, nettoyage au démarrage |
| `services/java_installs.py` | `JavaInstaller` : installations en arrière-plan (2 au plus), progression en mémoire, annulation |
| `services/java_selection.py` | `JavaSelector` : plus petite LTS ≥ Java requis, et le Java installé correspondant |

Seuls les Java de `runtimes/` serviront aux serveurs. L'installateur est créé
au démarrage ; à l'arrêt, les installations en cours sont annulées avant la
fermeture du client HTTP.

## Données utilisateur

Hors du dépôt, dans `%LOCALAPPDATA%\MineControl` par défaut
([ADR 0003](adr/0003-dossier-de-donnees.md)) :

```text
MineControl/
  database/minecontrol.db     (+ pre-migration/ : 5 dernières copies)
  servers/<id>/               un dossier par serveur, nommé par son identifiant
  cache/                      catalogue Mojang, Paper et Adoptium (JSON, régénérable)
  runtimes/<id>/              Java Temurin installés par MineControl
  backups/  logs/
```

Tout chemin construit à partir d'une donnée externe passe par
`resolve_within()`. Sont refusés : `..`, les chemins absolus ou UNC, les flux
NTFS (`fichier:flux`), les noms réservés (`CON`, `NUL`…) et les jonctions qui
pointent hors du dossier autorisé.

## Sécurité

- Écoute sur 127.0.0.1 uniquement ; l'adresse n'est pas configurable.
- `LocalOnlyMiddleware` ([ADR 0005](adr/0005-protection-api-locale.md)) :
  - en-tête `Host` hors adresses locales → 400 (contre le DNS rebinding) ;
  - `Origin` différente de MineControl ou de Vite → 403 (contre les requêtes
    d'autres sites, WebSockets compris).
- Requêtes sortantes : HTTPS seulement, vers Mojang, Paper et Adoptium (liste
  fermée, redirections comprises), réponses limitées à 16 Mo et validées par
  Pydantic. Les paquets Java ne sont téléchargés que depuis GitHub, avec
  vérification de la taille et du sha256 ; leur extraction est protégée contre
  la traversée de chemin et les archives démesurées.
- Rien de ce qui est téléchargé ou détecté n'est exécuté par MineControl à
  l'installation.
- Validation Pydantic de toutes les entrées ; aucune commande système reçue du
  frontend ; processus lancés sans shell.

## Frontend

- **Données** : TanStack Query, avec un rafraîchissement régulier (`/system`
  toutes les 3 s, `/servers` toutes les 5 s, `/health` et `/events` toutes
  les 10 s ; le catalogue est chargé une fois puis filtré dans le navigateur ;
  une installation de Java en cours est suivie chaque seconde). Les types viennent du schéma
  OpenAPI (`npm run api:types`) : pas de type d'API écrit à la main.
- **États** : chacun est explicite (chargement, vide, erreur avec bouton
  Réessayer, données non actualisées). Aucune valeur simulée : le graphique ne
  montre que les mesures prises depuis l'ouverture de la page.
- **Design** : thème sombre uniquement (anthracite, accents violets), défini par
  des variables CSS dans `src/index.css`, avec les composants shadcn/ui. Les
  couleurs des graphiques sont validées (contraste, daltonisme) ; ajouter une
  série demande de relancer la validation.
- **Production** : une seule origine, car le backend sert `frontend/dist`
  ([ADR 0007](adr/0007-origine-unique-en-production.md)). En développement,
  Vite (`127.0.0.1:5173`) relaie `/api` et `/ws` vers le backend.

## Points de vigilance Windows (pour la gestion des processus à venir)

- `Popen.terminate()` tue brutalement le processus (TerminateProcess) : on arrête
  un serveur en envoyant `stop` sur son entrée standard.
- Java doit être lancé avec `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`,
  sinon le Ctrl+C de la console (ou un rechargement de uvicorn) l'atteint aussi.
- Préférer `subprocess.Popen` et des threads de lecture à
  `asyncio.create_subprocess_exec` : uvicorn `--reload` utilise une boucle
  d'événements qui ne gère pas les sous-processus sur Windows.
- Processus orphelins : on les identifie par le couple PID + heure de création.
- Forcer l'encodage UTF-8 de la JVM ; gérer les fichiers verrouillés (WinError 32).
- Pare-feu : une règle par `java.exe`. Plages de ports exclues par Windows :
  `netsh int ipv4 show excludedportrange protocol=tcp`.
