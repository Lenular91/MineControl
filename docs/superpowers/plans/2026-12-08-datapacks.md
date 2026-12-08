# Datapacks depuis Modrinth — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** un onglet « Datapacks » sur tous les serveurs : catalogue Modrinth,
installation vérifiée dans `<level-name>/datapacks/`, liste, désactivation,
mises à jour, suppression, et « Appliquer maintenant » (`reload`).

**Architecture :** services backend dédiés (`datapacks.py` pour le dossier,
`datapack_installer.py` pour l'installation), table `installed_datapacks`
(migration `0016`), routeur `api/v1/datapacks.py` aux mêmes formes d'URL que
les plugins. Le catalogue réutilise `PluginCatalog` avec une nouvelle cible
`DATAPACK_CATALOG`. Côté interface, `AddonKind` gagne `"datapacks"` : la
recherche et le dialogue des versions existants sont réutilisés, la liste
installée et le bandeau « à appliquer » sont propres aux datapacks.

**Tech Stack :** FastAPI, SQLAlchemy, Alembic, Pydantic, zipfile ; React,
TanStack Query, Playwright.

**Spec :** `docs/superpowers/specs/2026-12-08-datapacks-design.md`

## Global Constraints

- Modrinth seulement ; versions dont `loaders` contient `datapack` et
  `game_versions` contient la version du serveur.
- Fichier `.zip` principal, sha512 vérifié, taille annoncée respectée, et
  `pack.mcmeta` lisible à la racine de l'archive, sinon refusé.
- Dossier : `<server_dir>/<level-name>/datapacks/` (`level-name` de
  `server.properties`, `world` par défaut), créé à la première installation.
- Désactiver : `.zip` → `.zip.disabled` ; un dossier part dans
  `<level-name>/datapacks-disabled/` (et en revient).
- Serveurs avant la 1.13 (sortie avant le 2018-07-18 dans le catalogue
  Mojang) : `datapacks_not_supported`.
- Suppression : nom du fichier répété (`confirm`), comme les plugins.
- `reload` envoyé par `Lifecycle.send_internal` uniquement, jamais une
  commande venue du navigateur.
- Commits : sujet terminé par `[skip ci]`, fichiers ajoutés un par un.
- Textes de l'interface en français ; code et commentaires en anglais.

## Review Focus

- Archive qui contient un dossier englobant (`MonPack/pack.mcmeta`) : refusée
  à l'installation, signalée `no_pack_mcmeta` si ajoutée à la main.
- Nom de dossier ou de fichier dangereux (`..`, lien, jonction) dans la
  liste ou les actions : refusé (`validate_component`, liens ignorés).
- Serveur dont le monde n'existe pas encore : l'installation crée le dossier,
  l'onglet dit « s'appliquera à la création du monde ».
- Désactiver un dossier alors que `datapacks-disabled/` contient déjà ce
  nom : `file_exists`, rien n'est déplacé.
- Changement fait serveur arrêté : aucun bandeau « à appliquer » au
  démarrage suivant.

---

### Task 1 : Lire et gérer le dossier des datapacks

**Files :**
- Create : `backend/src/minecontrol/services/datapacks.py`
- Test : `backend/tests/unit/test_datapacks.py`

**Interfaces :**
- Produces :
  - `DATAPACKS_DIR = "datapacks"`, `DISABLED_DIR = "datapacks-disabled"`
  - `class DatapackProblem(StrEnum)` : `INVALID_ZIP = "invalid_zip"`,
    `NO_PACK_MCMETA = "no_pack_mcmeta"`, `INVALID_PACK_MCMETA = "invalid_pack_mcmeta"`
  - `@dataclass DatapackInfo(file_name: str, enabled: bool, is_folder: bool,
    size_bytes: int, description: str | None, pack_format: int | None,
    worldgen: bool, problem: DatapackProblem | None, origin: DatapackOrigin | None = None)`
  - `@dataclass DatapackOrigin(project_id, project_name, version_id, version_name)`
  - `world_dir(server_dir: Path) -> Path`
  - `read_datapack(path: Path, *, enabled: bool) -> DatapackInfo`
  - `list_datapacks(server_dir: Path) -> list[DatapackInfo]` (actifs et
    désactivés, triés par nom sans casse, 500 au plus, liens ignorés)
  - `class DatapackManager(servers: ServerService, files: FileManager,
    released: Callable[[str], datetime | None])` avec
    `view(server_id) -> DatapacksView(supported: bool, world_exists: bool, datapacks: list[DatapackInfo])`,
    `require_supported(server_id) -> Server`,
    `set_enabled(server_id, file_name, *, enabled) -> DatapacksView`,
    `delete(server_id, file_name, *, confirm) -> DatapacksView`.
    `origin` reste `None` ici ; la Task 2 ajoute la table et
    `installed(server_id) -> list[InstalledDatapack]`.

Règles :
- `worldgen` vrai si l'archive ou le dossier contient une entrée
  `data/<ns>/worldgen/…`, `data/<ns>/dimension/…` ou
  `data/<ns>/dimension_type/…`.
- `description` : `pack.description` en texte (un composant JSON donne son
  champ `text`, une liste ses textes mis bout à bout), 200 caractères au plus.
- Archives de plus de 64 Mo lues pour leur seule liste d'entrées ; `pack.mcmeta`
  de plus de 64 Kio : `invalid_pack_mcmeta`.
- Événements (`record`) : `datapacks.enabled`, `datapacks.disabled`,
  `datapacks.deleted`, comme `PluginManager`.
- Actions sous `FileManager.guard` avec les chemins relatifs
  `<level>/datapacks/<nom>` et la cible.

- [ ] **Step 1 : tests qui échouent** — dans `test_datapacks.py`, avec un
  serveur `world` fabriqué dans `tmp_path` :
  - `test_zip_with_mcmeta_is_read` : `description == "Plus de recettes"`,
    `pack_format == 61`, `worldgen is False`, `problem is None`.
  - `test_worldgen_detected` : entrée `data/terralith/worldgen/biome/x.json`
    → `worldgen is True`.
  - `test_nested_folder_zip_has_no_mcmeta` : `MonPack/pack.mcmeta` →
    `problem == DatapackProblem.NO_PACK_MCMETA`.
  - `test_list_includes_folders_and_disabled` : `a.zip`, `b.zip.disabled`,
    dossier `c/pack.mcmeta`, dossier `datapacks-disabled/d/pack.mcmeta` →
    noms `["a.zip", "b.zip.disabled", "c", "d"]`, `enabled`
    `[True, False, True, False]`.
  - `test_level_name_is_followed` : `level-name=monde` → lu dans `monde/datapacks`.
  - `test_disable_zip_and_folder` (par `DatapackManager`) : `a.zip` →
    `a.zip.disabled` ; dossier `c` déplacé dans `datapacks-disabled/c`, puis
    réactivé et revenu.
  - `test_disable_folder_conflict` : `datapacks-disabled/c` existe déjà →
    `ConflictError` code `file_exists`, `datapacks/c` toujours là.
  - `test_delete_needs_confirmation` : mauvais `confirm` →
    `confirmation_mismatch`, fichier conservé ; bon `confirm` → supprimé
    (dossier supprimé récursivement).
  - `test_unsafe_name_refused` : `"../x.zip"` → code `invalid_path`.
  - `test_old_version_not_supported` : `released` renvoie 2017-06-07 →
    `view().supported is False`, `set_enabled` lève `datapacks_not_supported`.
- [ ] **Step 2 :** `uv run pytest tests/unit/test_datapacks.py -q` — Expected :
  FAIL (`ModuleNotFoundError: minecontrol.services.datapacks`).
- [ ] **Step 3 :** implémenter `services/datapacks.py` (modèle :
  `services/plugins.py` ; `zipfile` pour les archives, `read_properties` pour
  `level-name`, `validate_component`, `rename_with_retry`,
  `shutil.rmtree` pour un dossier).
- [ ] **Step 4 :** relancer — Expected : PASS ; puis ruff, mypy.
- [ ] **Step 5 : Commit** `feat(datapacks): read and manage a world's datapacks [skip ci]`
  (`origin` reste `None` jusqu'à la Task 2).

### Task 2 : Catalogue et installation vérifiée

**Files :**
- Modify : `backend/src/minecontrol/services/plugin_catalog.py` (cible
  `DATAPACK_CATALOG`, champ `worldgen` de `CatalogProject`)
- Modify : `backend/src/minecontrol/db/models.py` (`InstalledDatapack`,
  relation `Server.installed_datapacks` en cascade)
- Create : `backend/src/minecontrol/db/migrations/versions/20261208_0016_installed_datapacks.py`
- Create : `backend/src/minecontrol/services/datapack_installer.py`
- Modify : `backend/src/minecontrol/services/datapacks.py` (`origin` rempli
  depuis la table)
- Test : `backend/tests/unit/test_datapack_installer.py`, et un cas dans le
  test du catalogue existant

**Interfaces :**
- Consumes : Task 1 (`world_dir`, `read_datapack`, `DatapackManager`).
- Produces :
  - `DATAPACK_CATALOG = CatalogTarget("datapack", "Minecraft", "datapack", ("datapack",), (PluginSource.MODRINTH,))`
  - `CatalogProject.worldgen: bool = False` (vrai si `"worldgen"` est dans
    les catégories Modrinth du résultat)
  - `InstalledDatapack` : `id`, `server_id` (FK cascade), `project_id`,
    `project_name`, `version_id`, `version_name`, `file_name`, `size_bytes`,
    `sha512`, `installed_at` ; uniques `(project_id, server_id)` et
    `(file_name, server_id)`
  - `class DatapackInstaller(manager: DatapackManager, catalog: PluginCatalog, client: httpx2.Client)`
    avec `install(server_id, project_id, version_id) -> InstallResult`,
    `check_updates(server_id) -> list[UpdateCheck]`,
    `update(server_id, file_name, version_id) -> InstallResult`
    (réutiliser `InstallResult` et `UpdateCheck` de `plugin_installer.py`)
  - Codes d'erreur : `datapack_already_installed`, `datapack_version_not_found`,
    `datapack_not_found`, `not_a_datapack` (archive sans `pack.mcmeta`
    racine), `datapack_project_not_found`.

- [ ] **Step 1 : tests qui échouent** (`test_datapack_installer.py`, Modrinth
  et CDN simulés comme dans `test_plugin_install.py`) :
  - `test_install_puts_zip_in_world_datapacks` : fichier dans
    `world/datapacks/<nom>.zip`, ligne `InstalledDatapack` créée, `view()`
    montre `origin.project_name`.
  - `test_install_creates_folder_before_first_start` : pas de dossier `world`
    → créé ; `view().world_exists is False` avant l'installation (aucun
    `level.dat`).
  - `test_wrong_digest_refused` : sha512 faux → code `checksum_mismatch`
    (celui de `download_verified`), rien dans `datapacks/`.
  - `test_zip_without_root_mcmeta_refused` : → `not_a_datapack`.
  - `test_only_datapack_versions` : le catalogue demande
    `loaders=["datapack"]` (vérifié sur l'URL appelée).
  - `test_search_marks_worldgen` (test du catalogue) : un résultat avec la
    catégorie `worldgen` → `worldgen is True`.
  - `test_update_replaces_zip` : ancienne archive remplacée, ligne mise à jour.
  - `test_delete_removes_row` : `DatapackManager.delete` retire la ligne.
- [ ] **Step 2 :** `uv run pytest tests/unit/test_datapack_installer.py -q` —
  Expected : FAIL (import).
- [ ] **Step 3 :** modèle, migration `0016` (révision précédente : `0015`),
  installeur (modèle : `PluginInstaller` ; téléchargement dans
  `cache/uploads`, puis contrôle `pack.mcmeta`, déplacement sous
  `FileManager.guard`).
- [ ] **Step 4 :** relancer, puis toute la suite backend — Expected : PASS
  (dont le test qui compare les migrations aux modèles).
- [ ] **Step 5 : Commit** `feat(datapacks): verified install from Modrinth [skip ci]`

### Task 3 : API et « Appliquer maintenant »

**Files :**
- Create : `backend/src/minecontrol/services/datapack_changes.py`
- Create : `backend/src/minecontrol/schemas/datapacks.py`
- Create : `backend/src/minecontrol/api/v1/datapacks.py`
- Modify : `backend/src/minecontrol/api/v1/__init__.py` (ou le fichier qui
  inclut les routeurs), `backend/src/minecontrol/main.py`
- Test : `backend/tests/unit/test_datapacks_api.py`

**Interfaces :**
- Consumes : Tasks 1 et 2.
- Produces :
  - `class DatapackChanges` (en mémoire, verrou) : `changed(server_id, *, worldgen: bool)`,
    `pending(server_id) -> Pending | None` (`Pending(worldgen: bool)`),
    `clear(server_id)` ; `main.py` l'ajoute à `app.state.datapack_changes`
    et branche `clear` dans `processes.start_listeners`.
  - Routes (préfixe `/api/v1/servers/{server_id}/datapacks`) :
    - `GET ""` → `ServerDatapacksResponse(supported, world_exists, datapacks, pending: PendingResponse | None)`
    - `PUT "/{file_name}"` body `{enabled}` ; `DELETE "/{file_name}?confirm=…"`
    - `GET "/search"` et `GET "/versions"` : mêmes paramètres et réponses
      (`PluginSearchResponse`, `PluginVersionsResponse`) que les plugins,
      `worldgen` ajouté à `CatalogProjectResponse`
    - `POST ""` (installer) et `POST "/{file_name}/update"`, `GET "/updates"`
    - `POST "/reload"` → `Lifecycle.send_internal(server_id, "reload")`, puis
      `clear` ; refusé `datapacks_need_restart` (409) si le changement en
      attente touche la génération.
  - Un changement n'est noté que si le serveur tourne.

- [ ] **Step 1 : tests qui échouent** (`test_datapacks_api.py`, fixture
  `world` de `test_processes`) :
  - `test_list_and_disable` : `GET` puis `PUT enabled=false` → nom
    `x.zip.disabled`.
  - `test_change_while_running_is_pending` : serveur lancé, `PUT` →
    `pending == {"worldgen": false}` ; `POST /reload` → commande `reload`
    reçue par le faux serveur, `pending is None`.
  - `test_worldgen_change_needs_restart` : datapack `worldgen` activé serveur
    lancé → `POST /reload` code `datapacks_need_restart`.
  - `test_change_while_stopped_not_pending` : serveur arrêté → `pending is None`.
  - `test_start_clears_pending`.
  - `test_reload_needs_running_server` → `server_not_running`.
  - `test_old_server_not_supported` → `supported is False`.
- [ ] **Step 2 :** `uv run pytest tests/unit/test_datapacks_api.py -q` —
  Expected : FAIL (404).
- [ ] **Step 3 :** implémenter (modèle : `api/v1/plugins.py`) ; régénérer les
  types : `npm run -s api:types` dans `frontend/`.
- [ ] **Step 4 :** suite backend complète, ruff, mypy — Expected : PASS.
- [ ] **Step 5 : Commit** `feat(datapacks): API with apply now [skip ci]`
  (avec `frontend/src/api/schema.d.ts` régénéré).

### Task 4 : Onglet « Datapacks »

**Files :**
- Modify : `frontend/src/api/queries.ts` (`AddonKind` += `"datapacks"`,
  `useServerDatapacks`, `useSetDatapackEnabled`, `useDeleteDatapack`,
  `useApplyDatapacks` ; recherche, versions, installation et mises à jour
  passent par les hooks existants avec `kind = "datapacks"`)
- Modify : `frontend/src/features/servers/plugins/addons.ts` (`DATAPACKS: Addon`,
  catégories : toutes sauf `protection`, `admin`, `minigames`, `optimization`,
  `library`, `social`, `economy`)
- Modify : `PluginCatalog.tsx` (badge « Génération du monde » si `worldgen`)
- Create : `frontend/src/features/servers/datapacks/ServerDatapacks.tsx`,
  `InstalledDatapacks.tsx`, `ApplyBanner.tsx`
- Modify : `serverTabs.ts` (onglet `{id: "datapacks", label: "Datapacks", icon: Package}`
  après Plugins/Mods, visible pour tous les types), `ServerPage.tsx`
- Test : `frontend/e2e/server-datapacks.spec.ts` ; mettre à jour le nombre
  d'onglets dans `server-diagnostics.spec.ts`

Textes fixés :
- Description : « Datapacks depuis Modrinth : ils changent les règles du jeu
  (recettes, mobs, objets…) sur tous les serveurs, vérifiés avant d'être
  installés. »
- Monde pas encore créé : « Le monde n'existe pas encore : les datapacks
  s'appliqueront dès sa création, génération du terrain comprise. »
- Datapack de génération sur un monde existant : « Ne change que les zones
  jamais explorées. Redémarrez le serveur pour l'appliquer. »
- Bandeau : « Changements à appliquer » ; bouton « Appliquer maintenant » ;
  variante génération : « Redémarrez le serveur pour appliquer ces
  changements. » (bouton « Redémarrer », action de redémarrage existante).
- Avant 1.13 : « Les datapacks existent à partir de Minecraft 1.13. »
- Ajouté à la main : « Ajouté à la main » ; problèmes : `invalid_zip` « Ce
  fichier n'est pas une archive .zip valide. », `no_pack_mcmeta` « Pas de
  pack.mcmeta à la racine : Minecraft ne le chargera pas. »,
  `invalid_pack_mcmeta` « Son pack.mcmeta est illisible. »

- [ ] **Step 1 : tests e2e qui échouent** (API simulée comme
  `server-plugins.spec.ts`) :
  - `datapacks tab on a vanilla server lists packs and worldgen badge`
  - `install from catalogue then apply now sends reload`
  - `worldgen change asks for a restart`
  - `disable and delete with confirmation`
  - `world not created yet shows the notice`
  - `server before 1.13 shows the message`
- [ ] **Step 2 :** `npx playwright test e2e/server-datapacks.spec.ts` —
  Expected : FAIL.
- [ ] **Step 3 :** implémenter.
- [ ] **Step 4 :** `npx tsc -b`, `npx eslint src e2e`, `npm run -s build`,
  `npm run -s check:contrast`, suite Playwright complète — Expected : tout
  passe.
- [ ] **Step 5 : Commit** `feat(datapacks): datapacks tab with apply now [skip ci]`

### Task 5 : Essai réel et documentation

- [ ] **Step 1 :** sur un serveur de test créé pour l'occasion (jamais un
  serveur de l'utilisateur sans son accord) : installer un datapack de règles
  depuis Modrinth, serveur lancé, « Appliquer maintenant », puis vérifier
  avec `datapack list` qu'il est activé ; désactiver puis `reload`. Noter le
  comportement réel de `reload` dans l'ADR.
- [ ] **Step 2 :** ADR 0034 ; mettre à jour `docs/adr/README.md`,
  `docs/ROADMAP.md` (phase 27), `README.md`, `docs/ARCHITECTURE.md`.
- [ ] **Step 3 : Commit** `docs(datapacks): ADR 0034, roadmap and README for datapacks [skip ci]`
