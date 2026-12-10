# Pré-génération du monde — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** pré-générer le monde avec Chunky : une minute au plus à la
création, puis automatiquement quand le serveur tourne sans joueur.

**Architecture :** Chunky est installé comme les mods de performance
(`performance_mods.py`, généralisé à Paper). Un `PregenController` (fil de
fond + écouteur de console) pilote Chunky par des commandes internes
(`Lifecycle.send_internal`), lit sa progression dans la console, et met en
pause dès qu'un joueur est là. Une table `world_pregens` garde la zone cible
et l'avancement. Le job d'installation ajoute une étape « Préparation du
monde » bornée à 45 s quand le CLUF est accepté.

**Tech Stack :** FastAPI, SQLAlchemy + Alembic ; React, TanStack Query,
Playwright.

**Spec :** `docs/superpowers/specs/2026-12-10-pre-generation-design.md`

## Global Constraints

- Chunky : Modrinth `fALzjamp`, pour Paper (`plugins/`), Fabric (Fabric API
  requise, installée comme dépendance), NeoForge, Forge (`mods/`). Jamais
  pour Vanilla pur.
- Zones cibles : 1 000, 2 000 (défaut), 3 000, 5 000 blocs autour du spawn.
  Place estimée : `(2 * rayon // 16 + 1) ** 2` chunks × 8 Kio.
- Création : génération au plus **45 s**, puis pause et arrêt gracieux ;
  seulement si le CLUF est accepté et le Java du serveur installé.
- Automatique : reprise si serveur prêt (« Done ») et **0 joueur depuis
  60 s** (ou depuis le démarrage) ; pause dès qu'un joueur est compté ;
  joueurs inconnus (`None`) = on ne génère pas. Pause manuelle : plus
  d'automatique jusqu'à « Reprendre ».
- Commandes uniquement construites par MineControl (`send_internal`), jamais
  venues du frontend ; arrêt toujours gracieux ; CLUF jamais accepté
  d'office.
- Textes français ; ADR 0039 ; ROADMAP 32. Commits terminés par `[skip ci]`.
- L'essai réel démarre un serveur de test dans un dossier isolé (accord de
  l'utilisateur du 2026-12-10), CLUF accepté pour ce seul serveur, tout
  supprimé ensuite.

## Review Focus

- Un joueur se connecte pendant la génération automatique : `chunky pause`
  envoyé au tick suivant (test Task 2).
- Serveur arrêté pendant la génération : l'état reste « en attente »,
  reprise au prochain lancement vide (test Task 2).
- Création avec CLUF non accepté ou Java absent : aucun démarrage, serveur
  installé (test Task 3).
- « Passer » pendant la préparation : pause, arrêt gracieux, installation
  réussie (test Task 3).
- Changer la zone cible serveur lancé : nouvelle tâche Chunky, ancienne
  annulée (test Task 2).

---

## Tâches

### Task 1 : Chunky installable et suivi en base

**Files :**
- Modify : `backend/src/minecontrol/services/performance_mods.py`
  (dossier, lecteur et catalogue par logiciel, Paper inclus ;
  `install_addons`), `backend/src/minecontrol/db/models.py`
- Create : `backend/src/minecontrol/services/pregen.py` (table de lecture
  et parseur), migration `20261210_0018_world_pregens.py`
- Test : `backend/tests/unit/test_pregen.py`

**Interfaces :**
- Produces :
  ```python
  CHUNKY = PerformanceMod("fALzjamp", "Chunky", frozenset({PAPER, FABRIC, NEOFORGE, FORGE}))
  def install_addons(catalog, client, server_dir, software, minecraft_version,
      mods: Sequence[PerformanceMod], *, cancel=None, present=frozenset()) -> PerformanceResult
  # install_performance_mods(...) = install_addons(..., mods_for(software), ...)
  ADDON_CATALOGS: dict[ServerSoftware, CatalogTarget]   # MOD_CATALOGS + PAPER: PAPER_CATALOG
  class PregenState(StrEnum): WAITING, RUNNING, PAUSED_PLAYERS, PAUSED_USER, DONE
  class WorldPregen(Base):  # table world_pregens, server_id PK FK servers CASCADE
      radius_blocks: int; chunks: int = 0; percent: float = 0.0
      state: PregenState = WAITING; started: bool = False; updated_at
  RADII = (1000, 2000, 3000, 5000); DEFAULT_RADIUS = 2000
  def estimated_bytes(radius_blocks: int) -> int
  def pregen_available(software: ServerSoftware) -> bool   # CHUNKY.loaders
  @dataclass class ChunkyProgress: chunks: int; percent: float; finished: bool
  def parse_chunky(line: str) -> ChunkyProgress | None
  ```
- `parse_chunky` reconnaît, n'importe où dans la ligne :
  `Task running for <world>. Processed: <n> chunks (<p>%)` et
  `Task finished for <world>. Processed: <n> chunks (<p>%)` ; nombres avec
  séparateurs de milliers (`1,234`) acceptés. Lignes de chat (`<Bob> …`)
  ignorées.

- [ ] **Step 1 : tests** — `test_parse_running`, `test_parse_finished`
  (`finished is True`, 100.0), `test_parse_thousands`, `test_chat_is_ignored`,
  `test_estimated_bytes` (2000 → 251² × 8192), `test_available`
  (vanilla False, paper/fabric/neoforge/forge True),
  `test_install_chunky_on_paper` (faux Modrinth, jar dans `plugins/`, lu par
  `read_plugin`), `test_install_chunky_on_fabric_brings_fabric_api`,
  `test_world_pregen_row_goes_with_server` (cascade), migration couverte par
  `test_models::test_migration_matches_models`.
- [ ] **Step 2 :** `uv run pytest tests/unit/test_pregen.py -q` — FAIL.
- [ ] **Step 3 :** implémenter. Les tests de `test_performance_mods.py`
  restent verts.
- [ ] **Step 4 :** + `test_performance_mods.py`, `test_models.py`,
  `test_database.py` — PASS ; ruff, mypy.
- [ ] **Step 5 : Commit** `feat(pregen): Chunky install and pre-generation state [skip ci]`

### Task 2 : Pilotage automatique et API

**Files :**
- Modify : `services/pregen.py` (`PregenController`), `main.py`
  (écouteur de console, démarrage/arrêt du fil), `api/v1/` nouveau
  `pregen.py`, `schemas/pregen.py`, `api/router` (inclure)
- Test : `backend/tests/unit/test_pregen_controller.py`,
  `backend/tests/unit/test_pregen_api.py`

**Interfaces :**
- Produces :
  ```python
  class PregenController:  # ConsoleListener
      def __init__(self, database, lifecycle: Callable[[Session], Lifecycle],
                   players: Callable[[str], int | None], *, clock=utc_now,
                   tick_seconds: float = 5.0, empty_delay: timedelta = timedelta(seconds=60))
      def begin(self, server_id) / line(self, server_id, text) / end(self, server_id)
      def tick(self) -> None           # one pass over running servers (tests call it)
      def start(self) / shutdown(self)
      def pause(self, server_id) -> None    # PAUSED_USER (+ "chunky pause" if running)
      def resume(self, server_id) -> None   # WAITING, automatic again
      def set_radius(self, server_id, radius_blocks) -> None
      def preparing(self, server_id) -> ContextManager[None]  # tick ignores it (Task 3)
  ```
  - `players(server_id)` = `metrics.players(server_id)` → `len(names)` ou
    `None`.
  - Commandes : premier lancement de la tâche
    (`started` faux) : `chunky quiet 5`, `chunky spawn`,
    `chunky radius <r>`, `chunky start` puis `started = True` ; ensuite
    `chunky continue`. Pause : `chunky pause`. Zone changée serveur lancé :
    `chunky cancel`, `chunky confirm`, puis la séquence du premier lancement.
  - `line` : progression → `chunks`, `percent` (écrit en base au plus une
    fois par 5 s) ; `finished` → `DONE`, événement INFO
    `pregen.finished` « <serveur> : monde pré-généré jusqu'à <r> blocs ».
    Lignes `joined the game` → pause au tick suivant (le compteur vient de
    `players`).
  - `end` (serveur arrêté) : `RUNNING`/`PAUSED_PLAYERS` → `WAITING`.
- API :
  - `GET /api/v1/servers/{id}/pregen` → `PregenResponse { available: bool,
    installed: bool, radius_blocks: int | None, chunks, percent, state:
    PregenState | None, estimated_bytes: int | None, radii: list[int] }`.
  - `PUT /api/v1/servers/{id}/pregen` `{radius_blocks}` (dans `RADII`, sinon
    422 `invalid_radius`) : crée la ligne ; Chunky absent → l'installe
    (serveur arrêté, sinon 409 `server_running` ; Vanilla → 422
    `pregen_not_supported`).
  - `POST …/pregen/pause`, `POST …/pregen/resume` → `PregenResponse`.

- [ ] **Step 1 : tests contrôleur** (faux Lifecycle qui enregistre les
  commandes, `players` réglable, horloge réglable) :
  `test_empty_running_server_starts_the_task` (séquence exacte),
  `test_second_time_continues`, `test_player_pauses`,
  `test_resumes_after_one_empty_minute` (pas à 59 s, oui à 60 s),
  `test_unknown_players_never_generate`, `test_not_ready_is_left_alone`,
  `test_manual_pause_stops_automatic`, `test_progress_is_saved`,
  `test_finished_records_event`, `test_stop_returns_to_waiting`,
  `test_radius_change_cancels_and_restarts`, `test_preparing_is_ignored`.
- [ ] **Step 2 : tests API** : lecture d'un serveur Vanilla
  (`available False`), activation sur Fabric arrêté (Chunky installé, ligne
  2000), rayon invalide 422, serveur lancé sans Chunky 409, pause/reprise.
- [ ] **Step 3 :** FAIL, implémenter, PASS ; ruff, mypy ;
  `npm run -s api:types`, `npx tsc -b`.
- [ ] **Step 4 : Commit** `feat(pregen): automatic generation while the server is empty [skip ci]`

### Task 3 : À la création

**Files :**
- Modify : `schemas/servers.py` (`ServerCreate.pregen: bool = False`),
  `api/v1/servers.py`, `services/server_installs.py` (Chunky avec ou sans
  mods de performance, ligne `WorldPregen`, étape de préparation),
  `services/java_runtimes.py` (`InstallPhase.PREPARING_WORLD =
  "preparing_world"`), route `POST /api/v1/servers/{id}/install/skip-world`
- Test : `backend/tests/unit/test_pregen_create.py`

**Interfaces :**
- Consumes : `CHUNKY`, `install_addons`, `pregen_available` (Task 1) ;
  `PregenController.preparing` (Task 2).
- Produces :
  ```python
  ServerInstaller.start(..., pregen: bool = False)
  ServerInstaller.skip_world(server_id) -> None   # 404 install_not_found
  ServerInstaller.world_prep: Callable[[str, threading.Event], None] | None  # set in main
  PregenController.prepare(server_id: str, skip: threading.Event, budget: float = 45.0) -> None
  ```
  - `pregen` n'a d'effet que si `pregen_available(software)` après la
    transformation Vanilla optimisé, et jamais pour un modpack.
  - `prepare` : `lifecycle.start`, attendre « prêt » (3 min au plus, sinon
    abandon), séquence du premier lancement, attendre `budget` s ou
    `finished` ou `skip`, `chunky pause`, `lifecycle.stop` (gracieux), attendre
    l'arrêt. Tout échec : avertissement `pregen.prepare_failed`, jamais
    d'échec de l'installation. Appelé seulement si
    `server.eula_accepted_at` et le Java du serveur est installé.

- [ ] **Step 1 : tests** (faux `world_prep` pour le job ; contrôleur avec
  faux Lifecycle pour `prepare`) : `test_create_with_pregen_installs_chunky`
  (ligne 2000, `WAITING`), `test_no_eula_no_start`, `test_no_java_no_start`,
  `test_eula_runs_the_preparation` (phase `preparing_world` vue, puis
  `done`), `test_skip_world_stops_early`, `test_prepare_budget`
  (pause puis stop après 45 s d'horloge factice), `test_prepare_failure_is_a_warning`,
  `test_vanilla_pure_ignores_pregen`, `test_paper_gets_chunky_plugin`.
- [ ] **Step 2 :** FAIL, implémenter, PASS ; suite `test_server_create_api.py`,
  `test_optimized_create.py` ; ruff, mypy ; `api:types`.
- [ ] **Step 3 : Commit** `feat(pregen): short world preparation at creation [skip ci]`

### Task 4 : Interface

**Files :**
- Modify : `frontend/src/features/servers/create/form.ts` (`pregen`, vrai
  par défaut), `ConfirmStep.tsx` (case et texte selon le CLUF),
  `InstallStep.tsx` (« Préparation du monde » + bouton « Passer »),
  `lib/labels.ts` (`INSTALL_PHASE_LABELS.preparing_world`,
  `PREGEN_STATE_LABELS`), `api/queries.ts` (`usePregen`, `useSetPregen`,
  `usePausePregen`, `useResumePregen`, `useSkipWorld`)
- Create : `frontend/src/features/servers/PregenCard.tsx` (onglet
  d'aperçu du serveur), `frontend/e2e/pregen.spec.ts`

**Comportement :**
- Confirmation : case « Pré-générer le monde (recommandé) » pour tout
  logiciel sauf Vanilla pur. CLUF coché : « Le serveur démarrera environ
  une minute pour préparer le monde autour du spawn. » Sinon : « Le monde
  sera préparé automatiquement au premier lancement, tant que personne ne
  joue. » Vanilla pur : pas de case.
- Carte : zone (sélecteur 1 000 / 2 000 / 3 000 / 5 000 blocs, place
  estimée « ≈ 0,5 Go »), barre de progression (`percent`, chunks), état
  (`PREGEN_STATE_LABELS` : en attente du lancement, en cours, en pause —
  joueurs connectés, en pause, terminée), boutons Pause / Reprendre ;
  sans Chunky : « Activer la pré-génération » (désactivé serveur lancé, avec
  la raison) ; Vanilla pur : texte d'explication.
- [ ] **Step 1 : e2e** (réponses simulées) : case et deux textes selon le
  CLUF ; envoi `pregen: true` puis `false` ; phase de préparation et
  « Passer » (POST `skip-world`) ; carte : progression, pause/reprise,
  changement de zone (PUT), activation ; Vanilla pur sans case.
- [ ] **Step 2 :** FAIL ; implémenter ; PASS ; `tsc`, `eslint`, build,
  contraste, suite Playwright entière.
- [ ] **Step 3 : Commit** `feat(pregen): pre-generation in the wizard and on the server page [skip ci]`

### Task 5 : Essai réel et documentation

**Files :**
- Create : `docs/adr/0039-pre-generation.md`
- Modify : `docs/adr/README.md`, ADR 0038 (« Précisée par »),
  `docs/ROADMAP.md`, `README.md`, `docs/ARCHITECTURE.md`

- [ ] **Step 1 : essai réel** (dossier isolé, port libre, CLUF accepté pour
  ce seul serveur) : Vanilla optimisé 1.21.4 avec pré-génération ; mesurer
  la durée de la préparation et les chunks générés ; vérifier les lignes
  de Chunky contre `parse_chunky` (ajuster si besoin, avec test) ;
  relancer le serveur vide → reprise automatique ; simuler un joueur
  impossible : vérifier au moins pause/reprise manuelles ; ajuster
  l'estimation de place d'après la taille de `region/`. Tout supprimer.
- [ ] **Step 2 :** suite backend complète — PASS.
- [ ] **Step 3 :** ADR 0039, index, ADR 0038, ROADMAP (phase 32 cochée),
  README (« Pré-générer le monde »), ARCHITECTURE.
- [ ] **Step 4 : Commit** `docs(pregen): ADR 0039, roadmap and README [skip ci]`
