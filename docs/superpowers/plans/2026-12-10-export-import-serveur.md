# Exporter et importer un serveur — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** exporter un serveur (état actuel, sauvegardes, historique, réglages)
dans un seul `.minecontrol.zip`, et l'importer sur un autre PC comme un nouveau
serveur.

**Architecture :** un module de format (`server_package.py`) écrit et vérifie
le fichier. `ServerExporter` fait une sauvegarde fraîche par `BackupManager`
puis assemble le fichier dans `cache/exports/`. `ServerImporter` reçoit
l'envoi dans `cache/uploads/`, vérifie tout, crée le serveur par
`ServerCreation`, l'installe par `ServerInstaller`, puis remet la sauvegarde
fraîche avec `check_archive`/`extract`/`swap` de `backup_restore.py`. Les deux
tâches de fond gardent leur avancement en mémoire, comme les sauvegardes.

**Tech Stack :** FastAPI, SQLAlchemy, Pydantic, zipfile ; React, TanStack
Query, Playwright.

**Spec :** `docs/superpowers/specs/2026-12-10-export-import-serveur-design.md`

## Global Constraints

- Un fichier par serveur : `<nom>-<AAAA-MM-JJ>.minecontrol.zip` (nom nettoyé
  pour Windows).
- Contenu : `minecontrol-export.json`, `backups/<id>.zip` (stockés sans
  recompression), `stats.json`, `catalog.json`.
- La sauvegarde fraîche est une sauvegarde `manual` libellée « Export du
  JJ/MM/AAAA » (pas de nouveau type : pas de migration) ; le manifeste la
  désigne par `current_backup`.
- Jamais de CLUF repris : `eula_accepted_at` nul, `eula.txt` supprimé.
- `open_to_friends` et `start_with_app` faux à l'import ; secret MSMP
  régénéré (comme une création).
- Nom pris → « Nom (2) », « Nom (3) »… ; port pris → port libre suivant
  (jusqu'à +100, sinon `port_taken`) ; mémoire max > mémoire du PC →
  ramenée à la mémoire du PC (min ramené si besoin) ; ajustements renvoyés à
  l'interface.
- Import : pas de plafond fixe ; refus `insufficient_disk_space` si l'envoi
  ou l'extraction dépasse la place libre (marge `FREE_SPACE_MARGIN`).
- Format inconnu ou plus récent : `package_format_unsupported` ; fichier
  illisible ou piégé : `package_invalid` ; sauvegarde altérée :
  `backup_corrupted`.
- Échec d'import : serveur, dossier, sauvegardes et lignes supprimés.
- Fichiers d'export supprimés au lancement et après 24 h.
- Commits terminés par `[skip ci]`, fichiers ajoutés un par un ; textes en
  français, code en anglais.

## Review Focus

- Fichier qui contient `../x`, un chemin absolu ou `C:` dans ses noms :
  refusé avant toute écriture (test Task 1).
- Fichier coupé à mi-envoi : rien n'est créé, le fichier partiel est
  supprimé (test Task 4).
- Serveur exporté pendant qu'il tourne : sauvegarde à chaud existante, la
  sauvegarde fraîche est cohérente (test Task 2, serveur factice lancé).
- Import d'un serveur modpack (Fabric) : loader exact réinstallé, ligne
  `server_modpacks` recréée (test Task 3).
- Deux imports du même fichier : deux serveurs distincts, « Survie (2) »,
  ports différents, identifiants de sauvegardes neufs (test Task 3).

---

### Task 1 : Format du fichier

**Files :**
- Create : `backend/src/minecontrol/services/server_package.py`
- Test : `backend/tests/unit/test_server_package.py`

**Interfaces :**
- Produces :
  - `PACKAGE_FORMAT = 1`, `MANIFEST_NAME = "minecontrol-export.json"`,
    `SUFFIX = ".minecontrol.zip"`
  - Pydantic (`extra="forbid"`, bornes comme `CreateServerRequest`) :
    `PackageSettings` (name, software, minecraft_version, software_build,
    loader_version, memory_min_mb, memory_max_mb, port, max_players,
    gamemode, difficulty, motd, jvm_profile, restart_on_crash,
    daily_restart_minute, backup_interval_hours: int | None,
    backup_keep: int | None), `PackageBackup` (id, created_at, kind, label,
    minecraft_version, size_bytes, file_count, sha256, running),
    `PackageManifest` (format, app_version, exported_at, settings,
    backups: list[PackageBackup], current_backup: str)
  - `write_package(target: Path, manifest: PackageManifest, archives: dict[str, Path], stats: list[dict[str, Any]], catalog: dict[str, Any], *, progress: Callable[[int], None]) -> None`
    (écrit à côté puis renomme, comme `write_archive`)
  - `read_package(path: Path) -> OpenedPackage` avec
    `OpenedPackage(manifest, stats: list[dict[str, Any]], catalog: dict[str, Any], backups: dict[str, zipfile.ZipInfo])` ;
    vérifie : manifeste présent et ≤ 1 Mio, format connu, chaque nom
    d'entrée parmi les seuls attendus, `current_backup` présent parmi
    `backups`, aucune sauvegarde manquante ou en trop.
  - `extract_backup(path: Path, info: zipfile.ZipInfo, target: Path, sha256: str, *, cancel: threading.Event) -> None`
    (copie par blocs, sha256 vérifié sinon `backup_corrupted`)
  - `package_name(server_name: str, day: date) -> str`

- [ ] **Step 1 : tests qui échouent** :
  - `test_round_trip` : écrire puis lire → manifeste égal, `stats` et
    `catalog` égaux, archives extraites identiques octet par octet.
  - `test_archives_are_stored` : `compress_type == ZIP_STORED` pour
    `backups/*.zip`.
  - `test_unknown_format_refused` : `format: 2` → `package_format_unsupported`.
  - `test_unexpected_entry_refused` (paramétré `../x`, `C:/x`, `/x`,
    `backups/../a.zip`, `autre.txt`) → `package_invalid`.
  - `test_missing_current_backup_refused` → `package_invalid`.
  - `test_not_a_zip_refused` → `package_invalid`.
  - `test_corrupted_backup_detected` : sha256 faux → `backup_corrupted`, cible
    absente.
  - `test_package_name` : `package_name("Survie: été/2", date(2026,12,10))`
    → `"Survie- été-2-2026-12-10.minecontrol.zip"` (caractères interdits sous
    Windows remplacés par `-`).
- [ ] **Step 2 :** `uv run pytest tests/unit/test_server_package.py -q` —
  Expected : FAIL (import).
- [ ] **Step 3 :** implémenter.
- [ ] **Step 4 :** relancer, ruff, mypy — Expected : PASS.
- [ ] **Step 5 : Commit** `feat(transfer): server package format [skip ci]`

### Task 2 : Export

**Files :**
- Create : `backend/src/minecontrol/services/server_export.py`
- Modify : `backend/src/minecontrol/core/paths.py` (`exports_dir` dans
  `cache/exports`), `backend/src/minecontrol/main.py`
- Test : `backend/tests/unit/test_server_export.py`

**Interfaces :**
- Consumes : Task 1.
- Produces :
  - `ExportPhase` : `backing_up`, `packing`, `done`, `failed`
  - `ExportJob(server_id, phase, done_bytes, total_bytes, file_name: str | None, error_code, error_message, started_at)`
  - `ServerExporter(database, layout, backups: BackupManager, clock)` :
    `start(server, *, status, saver) -> ExportJob`, `job(server_id) -> ExportJob | None`,
    `file(server_id) -> Path` (`export_not_ready` sinon), `cleanup() -> None`
    (fichiers de plus de 24 h, et tout au lancement), `shutdown()`.
  - Une seule opération par serveur (`export_running`) ; refus si une
    sauvegarde ou une restauration tourne (`backup_running`).
  - Catalogue exporté : lignes `installed_plugins`, `installed_datapacks`,
    `server_modpacks` sans `id` ni `server_id`. Stats : lignes
    `player_stat_snapshots` (uuid, taken_at ISO, data en base64).
  - `main.py` : `app.state.exporter`, `cleanup()` au lancement, `shutdown()`
    à l'arrêt.

- [ ] **Step 1 : tests qui échouent** (fixture `world` de `test_processes`) :
  - `test_export_stopped_server` : job `done`, fichier lisible par
    `read_package`, `current_backup` est une sauvegarde `manual` libellée
    « Export du … », présente aussi dans les sauvegardes du serveur ;
    `settings.port` égal au port du serveur.
  - `test_export_keeps_every_backup_and_stats` : deux sauvegardes
    existantes + une photo de stats → 3 sauvegardes et 1 photo dans le fichier.
  - `test_export_running_server` : serveur factice lancé → `done`, la
    sauvegarde fraîche a `running is True`.
  - `test_one_export_at_a_time` → `export_running`.
  - `test_cleanup_removes_old_files` : horloge +25 h → fichier supprimé,
    `file()` lève `export_not_ready`.
- [ ] **Step 2 :** `uv run pytest tests/unit/test_server_export.py -q` —
  Expected : FAIL.
- [ ] **Step 3 :** implémenter (`BackupManager.start` puis attente de la fin
  du job dans le fil de l'export ; `write_package`).
- [ ] **Step 4 :** relancer — Expected : PASS.
- [ ] **Step 5 : Commit** `feat(transfer): export a server with its backups and history [skip ci]`

### Task 3 : Import

**Files :**
- Create : `backend/src/minecontrol/services/server_import.py`
- Test : `backend/tests/unit/test_server_import.py`

**Interfaces :**
- Consumes : Tasks 1 et 2 (un fichier exporté sert d'entrée aux tests).
- Produces :
  - `ImportPhase` : `checking`, `installing`, `restoring`, `done`, `failed`
  - `ImportJob(job_id, phase, server_id: str | None, adjustments: list[Adjustment], done_bytes, total_bytes, error_code, error_message, started_at)`
  - `Adjustment(field: Literal["name", "port", "memory"], before: str, after: str)`
  - `ServerImporter(database, layout, creation: Callable[[Session], ServerCreation], installer: ServerInstaller, system_memory_mb: int)` :
    `start(package: Path) -> ImportJob` (le fichier est pris en charge et
    supprimé à la fin), `job(job_id) -> ImportJob` (`import_not_found`),
    `shutdown()`.
  - Déroulé : `read_package` → ajustements → `ServerCreation.create(NewServer(…, accept_eula=False), loader=settings.loader_version)`
    → réglages de fiabilité et planning des sauvegardes → `installer.start`
    et attente → copie des sauvegardes (nouveaux ids, sha256 vérifié) →
    restauration de `current_backup` (`check_archive`, `extract`, `swap`,
    `update_properties(managed_properties(server))`, `eula.txt` supprimé) →
    lignes stats et catalogue → événement `server.imported`.
  - Échec à n'importe quelle étape : serveur supprimé (ligne, dossier,
    sauvegardes).

- [ ] **Step 1 : tests qui échouent** (un fichier produit par l'exporteur de
  la Task 2, puis le serveur d'origine supprimé ou gardé selon le cas) :
  - `test_import_recreates_the_server` : `done` ; mêmes réglages ; monde
    restauré (fichier témoin dans `world/`) ; 3 sauvegardes listées avec
    leurs libellés ; photos de stats présentes ; `eula_accepted_at is None`
    et pas de `eula.txt` ; `open_to_friends is False`.
  - `test_import_twice_adjusts_name_and_port` : serveur d'origine gardé →
    nom « Survie (2) », port différent, `adjustments` les liste,
    `server.properties` porte le nouveau port, ids de sauvegardes différents.
  - `test_memory_lowered` : `system_memory_mb=2048`, export à 4096 →
    `memory_max_mb == 2048`, ajustement `memory`.
  - `test_modpack_server` : serveur Fabric avec ligne `server_modpacks` →
    loader identique, ligne recréée.
  - `test_failure_leaves_nothing` : installation qui échoue (jar
    introuvable) → `failed`, aucun serveur, aucun dossier, aucune sauvegarde.
  - `test_corrupted_backup_leaves_nothing` → `backup_corrupted`, rien créé.
- [ ] **Step 2 :** `uv run pytest tests/unit/test_server_import.py -q` —
  Expected : FAIL.
- [ ] **Step 3 :** implémenter.
- [ ] **Step 4 :** relancer, puis toute la suite backend — Expected : PASS.
- [ ] **Step 5 : Commit** `feat(transfer): import a server on another PC [skip ci]`

### Task 4 : API

**Files :**
- Create : `backend/src/minecontrol/schemas/transfer.py`,
  `backend/src/minecontrol/api/v1/transfer.py`
- Modify : `backend/src/minecontrol/api/v1/__init__.py`
- Test : `backend/tests/unit/test_transfer_api.py`

**Interfaces :**
- Routes :
  - `POST /api/v1/servers/{id}/export` → `ExportJobResponse` (202)
  - `GET /api/v1/servers/{id}/export` → `ExportJobResponse | null`
  - `GET /api/v1/servers/{id}/export/file` → le fichier
    (`Content-Disposition` avec `package_name`)
  - `POST /api/v1/servers/import?size=` (corps brut, flux) → `ImportJobResponse` (202)
  - `GET /api/v1/servers/import/{job_id}` → `ImportJobResponse`
- L'envoi est écrit par blocs dans `cache/uploads/`, la place libre vérifiée
  d'après `size` puis au fil de l'eau ; coupé : fichier supprimé, rien créé.

- [ ] **Step 1 : tests qui échouent** :
  - `test_export_then_download` : `POST` puis attente `done`, `GET /file` →
    200, nom `Survie-….minecontrol.zip`, lisible par `read_package`.
  - `test_download_before_done` → `export_not_ready`.
  - `test_import_round_trip` : le fichier téléchargé envoyé à `/import`,
    attente `done`, `GET /servers` montre le nouveau serveur.
  - `test_import_too_large_for_disk` : `size` énorme →
    `insufficient_disk_space`, aucun fichier dans `uploads`.
  - `test_import_not_a_package` → job `failed`, `package_invalid`.
- [ ] **Step 2 :** `uv run pytest tests/unit/test_transfer_api.py -q` —
  Expected : FAIL.
- [ ] **Step 3 :** implémenter ; `npm run -s api:types`.
- [ ] **Step 4 :** suite backend, ruff, mypy — Expected : PASS.
- [ ] **Step 5 : Commit** `feat(transfer): export and import API [skip ci]`

### Task 5 : Interface

**Files :**
- Modify : `frontend/src/api/queries.ts` (`useServerExport`,
  `useStartExport`, `useImportServer` avec avancement d'envoi,
  `useImportJob`)
- Create : `frontend/src/features/servers/transfer/ExportDialog.tsx`,
  `ImportDialog.tsx`
- Modify : `ServerActions.tsx` (« Exporter »), `ServersPage.tsx`
  (« Importer un serveur » à côté de « Nouveau serveur »)
- Test : `frontend/e2e/server-transfer.spec.ts`

Textes fixés :
- Export : titre « Exporter ce serveur » ; « Le fichier contient le monde,
  les réglages, toutes les sauvegardes et l'historique des statistiques. » ;
  phases « Sauvegarde en cours… », « Préparation du fichier… » ; bouton
  « Télécharger le fichier ».
- Import : titre « Importer un serveur » ; « Choisissez un fichier
  .minecontrol.zip exporté depuis MineControl. » ; phases « Envoi du
  fichier… », « Vérification… », « Installation du serveur… »,
  « Restauration du monde… » ; fin : « Serveur importé. Acceptez le CLUF
  Minecraft avant de le démarrer. » ; ajustements : « Nom changé en … (déjà
  pris) », « Port changé en … (déjà pris) », « Mémoire ramenée à … Mo (ce PC
  en a moins) ».

- [ ] **Step 1 : tests e2e qui échouent** (API simulée) :
  - `export shows progress then offers the download`
  - `import sends the file, shows phases and adjustments, then opens the server`
  - `import of an invalid file explains the error`
- [ ] **Step 2 :** `npx playwright test e2e/server-transfer.spec.ts` —
  Expected : FAIL.
- [ ] **Step 3 :** implémenter.
- [ ] **Step 4 :** `npx tsc -b`, `npx eslint src e2e`, `npm run -s build`,
  `npm run -s check:contrast`, suite Playwright complète — Expected : tout
  passe.
- [ ] **Step 5 : Commit** `feat(transfer): export and import in the interface [skip ci]`

### Task 6 : Essai réel et documentation

- [ ] **Step 1 :** dans un dossier de données isolé, avec un serveur de test
  créé pour l'occasion (jamais un serveur de l'utilisateur sans son accord) :
  exporter, importer dans un second dossier isolé, comparer monde,
  sauvegardes et réglages.
- [ ] **Step 2 :** ADR 0035 ; `docs/adr/README.md`, `docs/ROADMAP.md`
  (phase 28), `README.md` (section « Changer de PC »), `docs/ARCHITECTURE.md`.
- [ ] **Step 3 : Commit** `docs(transfer): ADR 0035, roadmap and README for server transfer [skip ci]`
