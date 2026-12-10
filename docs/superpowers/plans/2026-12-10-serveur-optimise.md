# Serveur optimisé dès la création — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** une case « Serveur optimisé » (cochée) à la création : mods de
performance serveur, Vanilla optimisé sur Fabric, réglages
`server.properties` plus fluides.

**Architecture :** une table de mods de performance par loader
(`services/performance_mods.py`) installés par le job d'installation à la
place de / à côté de Fabric API (même schéma : version la plus récente,
SHA-512, ligne `InstalledPlugin`, jamais d'échec de l'installation). Une
colonne `vanilla_optimized` marque un serveur Fabric présenté comme Vanilla.
Une route dit à l'assistant quels mods existent pour une version.

**Tech Stack :** FastAPI, SQLAlchemy + Alembic, httpx ; React, TanStack
Query, Playwright.

**Spec :** `docs/superpowers/specs/2026-12-10-serveur-optimise-design.md`

## Global Constraints

- Mods (Modrinth) : Lithium `gvQqBUqZ` (fabric, neoforge), FerriteCore
  `uXXizFIs` (fabric, neoforge, forge), Krypton `fQEb0iXm` (fabric),
  ModernFix `nmDcB62a` (fabric, neoforge, forge). Ordre d'affichage :
  Lithium, FerriteCore, Krypton, ModernFix.
- Version choisie : la plus récente pour le loader et la version du jeu,
  release puis beta puis alpha (`fabric_api.choose`). SHA-512 vérifié,
  hôtes `DOWNLOAD_HOSTS`. Dépendance requise absente du serveur : installée
  aussi (même règle).
- Un mod absent ou en échec n'interrompt jamais l'installation du serveur.
- `server.properties` d'un serveur optimisé : `sync-chunk-writes=false`,
  `view-distance=12` ; `simulation-distance` non touché (10). Écrits
  seulement si la clé n'est pas déjà dans le fichier (une réinstallation
  ne défait pas un réglage de l'utilisateur).
- Vanilla optimisé = serveur `fabric` + `vanilla_optimized = true`, sans
  Fabric API (sauf dépendance), logo Vanilla, libellé « Vanilla optimisé ».
- Pas pour : Paper, serveurs créés depuis un modpack, serveurs existants.
- CLUF jamais accepté d'office ; textes français ; ADR 0038 ; ROADMAP 31.
- Commits terminés par `[skip ci]`, fichiers ajoutés un par un.

## Review Focus

- Version Vanilla sans Fabric (snapshot récent, 1.13-) avec « optimisé » :
  serveur Vanilla pur, jamais une erreur (test Task 2).
- Réinstallation d'un serveur optimisé dont l'utilisateur a mis
  `view-distance=8` : la valeur reste 8 (test Task 1).
- Modrinth injoignable pendant l'installation : serveur installé, événement
  d'avertissement (test Task 1).
- Export/import d'un Vanilla optimisé : il reste « Vanilla optimisé »
  (test Task 2).
- Modrinth injoignable dans l'assistant : la case reste cochée avec
  « liste vérifiée à l'installation » (test Task 3).

---

## Tâches

### Task 1 : Installation des mods de performance

**Files :**
- Create : `backend/src/minecontrol/services/performance_mods.py`
- Modify : `backend/src/minecontrol/services/server_installs.py`
  (`start(..., performance: bool = False)`, ensemble `_performance` comme
  `_fabric_api`, étape après Fabric API, propriétés),
  `backend/src/minecontrol/main.py` (catalogue par logiciel),
  `backend/src/minecontrol/services/server_properties.py`
  (`OPTIMIZED_PROPERTIES`)
- Test : `backend/tests/unit/test_performance_mods.py`

**Interfaces :**
- Produces :
  ```python
  @dataclass(frozen=True, slots=True)
  class PerformanceMod: project_id: str; name: str; loaders: frozenset[ServerSoftware]
  PERFORMANCE_MODS: tuple[PerformanceMod, ...]          # the table above, in order
  def mods_for(software: ServerSoftware) -> tuple[PerformanceMod, ...]
  @dataclass(frozen=True, slots=True)
  class PerformanceResult:
      installed: list[tuple[str, CatalogVersion, CatalogFile, str]]  # (project_id, version, file, file_name)
      missing: list[str]      # names without a version for this game version
      failed: list[str]       # names whose download or check failed
  def install_performance_mods(catalog: PluginCatalog, client: httpx2.Client, server_dir: Path,
      software: ServerSoftware, minecraft_version: str, *, cancel: threading.Event | None = None,
      present: set[str] = frozenset()) -> PerformanceResult   # present: project ids already installed (Fabric API)
  OPTIMIZED_PROPERTIES = {"sync-chunk-writes": "false", "view-distance": "12"}
  ```
  - `ServerInstaller.__init__` : `mods: Callable[[ServerSoftware], PluginCatalog] | None`
    (catalogue Modrinth du loader : `FABRIC_CATALOG`, `NEOFORGE_CATALOG`,
    `FORGE_CATALOG`) au lieu d'une fabrique sans argument ; Fabric API
    l'appelle avec `FABRIC`.
- Règles : chaque jar lu par le lecteur du loader (`FABRIC_MODS.read`,
  `NEOFORGE_MODS.read`, `FORGE_MODS.read`) : `problem` non nul → `failed`.
  Lignes `InstalledPlugin` comme Fabric API. Événements : INFO
  `mods.performance_installed` « <serveur> : mods de performance installés :
  Lithium, FerriteCore… » (+ « sans version pour <version> : … » s'il en
  manque) ; WARNING `mods.performance_failed` pour les échecs (« installez-les
  depuis l'onglet Mods »). Propriétés optimisées ajoutées après
  `update_properties(managed)`, pour les clés absentes du fichier.

- [ ] **Step 1 : tests** (faux catalogue Modrinth comme `test_mod_install.py`)
  - `test_mods_for_each_loader` : fabric → 4 noms dans l'ordre ; neoforge →
    Lithium, FerriteCore, ModernFix ; forge → FerriteCore, ModernFix ;
    vanilla et paper → ().
  - `test_installs_the_available_mods` : Fabric 1.21.4, Krypton sans
    version → `installed` 3, `missing == ["Krypton"]`, jars dans `mods/`.
  - `test_bad_checksum_is_a_failure` : sha512 faux pour Lithium → `failed
    == ["Lithium"]`, aucun `.part` restant, les autres installés.
  - `test_required_dependency_is_installed` : version de Krypton qui requiert
    Fabric API → Fabric API installée aussi.
  - `test_install_job_with_performance` (API, `Setup` de
    `test_server_create_api.py`) : création Fabric avec `performance`
    interne → serveur installé, lignes `InstalledPlugin`, événement
    `mods.performance_installed`, `server.properties` contient
    `sync-chunk-writes=false` et `view-distance=12`.
  - `test_reinstall_keeps_user_distance` : `view-distance=8` écrit à la
    main, réinstallation → toujours 8.
  - `test_modrinth_down_still_installs` : catalogue injoignable → serveur
    `installed`, événement WARNING.
- [ ] **Step 2 :** `uv run pytest tests/unit/test_performance_mods.py -q` — Expected : FAIL.
- [ ] **Step 3 :** implémenter.
- [ ] **Step 4 :** tests + `test_server_create_api.py`, `test_mod_install.py`
  — Expected : PASS ; ruff, mypy.
- [ ] **Step 5 : Commit** `feat(optimized): install performance mods with a new server [skip ci]`

### Task 2 : Création et Vanilla optimisé

**Files :**
- Create : migration `backend/src/minecontrol/db/migrations/versions/20261210_0017_vanilla_optimized.py`
- Modify : `db/models.py` (`Server.vanilla_optimized: bool`, défaut
  `False`), `schemas/servers.py` (`ServerCreate.optimized: bool = True`,
  `ServerResponse.vanilla_optimized: bool`), `api/v1/servers.py`
  (création), `services/server_package.py` + `server_import.py` (le champ
  suit l'export, absent = `False`), `api/v1/catalog.py` (route),
  `frontend/src/api/schema.ts`
- Test : `backend/tests/unit/test_optimized_create.py`

**Interfaces :**
- Consumes : `mods_for`, `ServerInstaller.start(..., performance=)` (Task 1).
- Produces :
  - Création : `optimized and software == vanilla and fabric disponible pour
    la version` (champ `fabric` du catalogue des versions) → serveur
    `fabric` (loader stable actuel), `vanilla_optimized=True`, installé avec
    `fabric_api=False, performance=True`. `optimized and software in
    {fabric, neoforge, forge}` → `performance=True`. Sinon `False`.
    `optimized` ignoré pour Paper.
  - `GET /api/v1/catalog/performance?software=<vanilla|fabric|neoforge|forge>&minecraft_version=<v>`
    → `PerformanceAvailability { loader: ServerSoftware | null, mods:
    [{project_id, name, available: bool}], reachable: bool }` ; `loader` =
    `fabric` pour Vanilla si Fabric couvre la version, `null` sinon (alors
    `mods` vide) ; Modrinth injoignable → `reachable=false`, `available`
    tous `false`.
- [ ] **Step 1 : tests**
  - `test_vanilla_optimized_runs_on_fabric` : création `vanilla` 26.3
    `optimized=true` → réponse `software == "fabric"`,
    `vanilla_optimized is True` ; aucun `fabric-api*.jar` sauf dépendance.
  - `test_vanilla_without_fabric_stays_vanilla` : version sans Fabric →
    `software == "vanilla"`, `vanilla_optimized is False`, 201.
  - `test_not_optimized_is_plain` : `optimized=false` → vanilla, aucune
    propriété optimisée.
  - `test_paper_ignores_optimized`.
  - `test_export_keeps_vanilla_optimized` : manifeste écrit puis relu →
    `vanilla_optimized` conservé ; manifeste sans le champ → `False`.
  - `test_availability_route` : fabric 1.21.4 → 4 mods avec `available` ;
    vanilla sur version sans Fabric → `loader is None`, `mods == []` ;
    Modrinth injoignable → `reachable is False`.
  - Migration : montée et descente (comme les tests de migration existants).
- [ ] **Step 2 :** `uv run pytest tests/unit/test_optimized_create.py -q` — Expected : FAIL.
- [ ] **Step 3 :** implémenter ; `npm run -s api:types`.
- [ ] **Step 4 :** tests + suite `test_server_create_api.py`,
  `test_server_export.py`, `test_server_import.py`, `test_database.py` —
  Expected : PASS ; ruff, mypy, `npx tsc -b`.
- [ ] **Step 5 : Commit** `feat(optimized): optimized creation and Vanilla on Fabric [skip ci]`

### Task 3 : Interface

**Files :**
- Modify : `frontend/src/features/servers/create/form.ts` (`optimized:
  boolean`, `true` par défaut, envoyé en `optimized`),
  `VersionStep.tsx` (case et liste), `ConfirmStep.tsx` (ligne
  « Optimisation »), `frontend/src/api/queries.ts`
  (`usePerformanceAvailability(software, version)`),
  `frontend/src/lib/labels.ts` (`softwareLabel(server)` : « Vanilla
  optimisé » si `vanilla_optimized`, sinon `SOFTWARE_LABELS`),
  `ServerCard.tsx`, `ServerPage.tsx`, `dashboard/ServersCard.tsx`
  (`softwareLabel`), `ServerLogo.tsx` (logo Vanilla si `vanilla_optimized`)
- Create : `frontend/e2e/optimized-server.spec.ts`

**Interfaces :**
- Consumes : route et champs de la Task 2.
- Comportement :
  - Case « Serveur optimisé (recommandé) », cochée, pour Vanilla, Fabric,
    NeoForge, Forge ; absente pour Paper. Dessous : « Installe Lithium,
    FerriteCore, Krypton et ModernFix : le serveur est plus fluide et
    consomme moins de mémoire. » (noms des mods `available`).
  - Vanilla : « Le serveur tourne sur Fabric ; vos amis se connectent avec
    le launcher officiel, sans rien installer. »
  - Aucun mod / pas de Fabric : case grisée et décochée, « Aucun mod de
    performance n'existe encore pour <version> : le serveur sera
    <logiciel> standard. »
  - Modrinth injoignable : case cochée, « Liste vérifiée à l'installation. »
  - Vanilla optimisé : la case Fabric API n'apparaît pas (Fabric seul).
  - Récapitulatif : « Optimisation : Lithium, FerriteCore… · vue 12 » ou
    « Non ».
  - Cartes et page : « Vanilla optimisé 26.3 », logo Vanilla.
- [ ] **Step 1 : tests e2e** (réponses simulées) : case cochée par défaut et
  noms affichés ; Paper sans case ; version sans mod → case grisée ;
  envoi `optimized: true` puis `false` après décochage ; carte d'un serveur
  `vanilla_optimized` → « Vanilla optimisé » et `[data-logo="vanilla"]`.
- [ ] **Step 2 :** `npx playwright test e2e/optimized-server.spec.ts` — Expected : FAIL.
- [ ] **Step 3 :** implémenter.
- [ ] **Step 4 :** tests ; `npx tsc -b`, `npx eslint src e2e`, `npm run -s build`,
  `npm run -s check:contrast`, suite Playwright entière — Expected : PASS.
- [ ] **Step 5 : Commit** `feat(optimized): optimized server option in the wizard [skip ci]`

### Task 4 : Essai réel et documentation

**Files :**
- Create : `docs/adr/0038-serveur-optimise.md`
- Modify : `docs/adr/README.md`, `docs/adr/0021-diagnostic-et-performances.md`
  (« Précisée par ADR 0038 »), `docs/ROADMAP.md` (phase 31 ; ajouter
  « Phase 32 : pré-génération du monde » non cochée), `README.md`,
  `docs/ARCHITECTURE.md`

- [ ] **Step 1 : essai réel** dans un dossier de données isolé : créer un
  Vanilla optimisé 1.21.4 et un NeoForge optimisé (CLUF non accepté,
  serveurs jamais démarrés) ; vérifier les jars de `mods/` (SHA-512 contre
  Modrinth), `server.properties`, l'événement. Dossier supprimé ensuite.
- [ ] **Step 2 :** suite backend complète — Expected : PASS.
- [ ] **Step 3 :** ADR 0038, index, ADR 0021, ROADMAP, README, ARCHITECTURE.
- [ ] **Step 4 : Commit** `docs(optimized): ADR 0038, roadmap and README [skip ci]`
