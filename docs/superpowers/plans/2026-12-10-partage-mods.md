# Partager les mods avec les joueurs — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** depuis l'onglet Mods d'un serveur Fabric, NeoForge ou Forge,
préparer un `.mrpack` (launchers) et un `.zip` (launcher officiel) des mods
dont les joueurs ont besoin.

**Architecture :** `services/mod_share.py` dresse la liste des mods à partager
(jars activés de `mods/`, reconnus sur Modrinth par empreinte, plus les mods
réservés aux joueurs du pack d'origine d'un serveur modpack), puis un
`ModSharer` prépare le fichier demandé en tâche de fond dans `cache/shares/`,
comme l'export (ADR 0035). Routes `/servers/{id}/share…`, fenêtre
`ShareModsDialog` côté interface.

Choix du plan : tous les jars (du catalogue ou ajoutés à la main) sont
reconnus de la même façon, par leur sha512 en une requête Modrinth ; la
ligne `InstalledPlugin` n'est pas nécessaire et un jar ajouté à la main
qui existe sur Modrinth devient un lien, comme le veut la conception.

**Tech Stack :** FastAPI, Pydantic, httpx (client existant), zipfile ;
React, TanStack Query, Playwright.

**Spec :** `docs/superpowers/specs/2026-12-10-partage-mods-design.md`

## Global Constraints

- Serveurs Fabric, NeoForge et Forge seulement ; Vanilla et Paper :
  `mods_not_supported` (code existant).
- Seuls les jars **activés** (`*.jar`, jamais `*.jar.disabled`).
- Modrinth seul service interrogé (`MODRINTH_API`), aucun envoi à un tiers.
- Tout téléchargement par `download_verified` sur `DOWNLOAD_HOSTS`, vérifié
  par sha512 ; noms de fichiers validés par `validate_component`.
- Fichiers dans `cache/shares/`, effacés après 24 h et au lancement suivant.
- Seuil d'avertissement : 10 Mo = `10 * 1024 * 1024` octets (« Discord le
  refusera »), sites proposés : WeTransfer, Swisstransfer (texte, pas de lien
  automatique).
- Liens des installateurs : Fabric `https://fabricmc.net/use/installer/`,
  NeoForge `https://neoforged.net/`, Forge
  `https://files.minecraftforge.net/`.
- Textes de l'interface et `LISEZMOI.txt` en français, code et commentaires
  en anglais.
- Commits terminés par `[skip ci]`, fichiers ajoutés un par un.

## Review Focus

- Modrinth injoignable : la liste s'affiche quand même, tous les mods cochés
  et décochables, téléchargements possibles (test Task 1 + Task 4).
- Mod désactivé ou mod « serveur seulement » : jamais dans les fichiers
  (tests Task 1 et Task 2).
- Deux jars au même nom dans le pack d'origine et dans `mods/` : un seul
  dans le pack (test Task 1).
- Téléchargement d'un mod réservé aux joueurs dont l'empreinte ne correspond
  pas : préparation en échec, aucun fichier laissé (test Task 2).
- Le `.mrpack` produit est relu par `read_modpack` sans erreur (test Task 2).

---

## Tâches

### Task 1 : Liste des mods à partager

**Files :**
- Create : `backend/src/minecontrol/services/mod_share.py`
- Modify : `backend/src/minecontrol/services/remote.py` (POST JSON),
  `backend/src/minecontrol/services/modpacks.py` (fichiers des joueurs)
- Test : `backend/tests/unit/test_mod_share.py`,
  `backend/tests/unit/test_modpacks.py` (ajouts)

**Interfaces :**
- Produces :
  - `RemoteJson.post(url: str, payload: object) -> Any` : même contrôle des
    hôtes, de la taille et des erreurs que `fetch` (`source_unreachable`).
  - `players_files(path: Path) -> PlayersPack` dans `modpacks.py` :
    `PlayersPack(files: tuple[PackFile, ...], overrides: Mapping[str, str])`
    — fichiers de l'index avec `env.client != "unsupported"` **et**
    `env.server == "unsupported"` (ceux que le serveur n'a pas), et entrées
    de `overrides/` puis `client-overrides/` (la seconde gagne) hors
    `mods/` ; mêmes contrôles de chemin et de taille que `read_modpack`.
  - Dans `mod_share.py` :
    ```python
    class ShareSource(StrEnum): MODRINTH = "modrinth"; BY_HAND = "by_hand"; PACK = "pack"
    @dataclass(frozen=True, slots=True)
    class ShareItem:
        file_name: str; name: str; size: int; sha1: str; sha512: str
        url: str | None            # None: jar joined to the files (BY_HAND)
        source: ShareSource; side: PlayersSide
        included: bool             # checked by default
        locked: bool               # REQUIRED / PLAYERS_FIRST: cannot be unchecked
    @dataclass(frozen=True, slots=True)
    class ShareView:
        minecraft: str; software: ServerSoftware; loader_version: str
        modrinth_reachable: bool
        items: list[ShareItem]     # sorted: included first, then by name
        overrides_bytes: int       # pack overrides joined to both files
    def share_view(server: Server, layout: DataLayout, remote: RemoteJson, session: Session) -> ShareView
    ```
- Règles (de la conception) :
  - sha1 et sha512 de chaque jar activé de `mods/` ; une requête
    `POST {MODRINTH_API}/version_files` `{"hashes": [...sha512], "algorithm":
    "sha512"}` ; trouvé → `MODRINTH`, `url` = fichier dont le sha512
    correspond, `name` = titre du projet ; non trouvé → `BY_HAND`, `name` =
    nom lu dans le jar (`PluginInfo.name`) ou le nom du fichier.
  - Côté joueurs par `PluginCatalog(remote, …).players(project_ids)`
    (une requête) : `SERVER_ONLY` → `included=False` ; `REQUIRED`,
    `PLAYERS_FIRST` → `included=True, locked=True` ; `OPTIONAL`,
    `UNKNOWN` → `included=True, locked=False`.
  - `BY_HAND` : `side=UNKNOWN`, sauf Fabric `PluginInfo.server_only` →
    `SERVER_ONLY`.
  - Serveur avec `ServerModpack` : ajouter `players_files(kept_pack(...))`
    en `PACK` (`url` = première URL `cdn.modrinth.com` du fichier, `side`
    `OPTIONAL` si `env.client == "optional"` sinon `PLAYERS_FIRST`),
    sans doublon de nom avec `mods/` (le jar de `mods/` gagne) ;
    `overrides_bytes` = somme des tailles des overrides.
  - Modrinth injoignable (`UnavailableError`) : `modrinth_reachable=False`,
    tous les jars `BY_HAND` avec `side=UNKNOWN`, `included=True`,
    `locked=False` ; les fichiers `PACK` gardent leur URL.

- [ ] **Step 1 : tests (fausse `RemoteJson`, dossier serveur temporaire)**
  - `test_required_mod_is_locked` : un jar reconnu, projet `client_side:
    required, server_side: required` → `included and locked`,
    `source == MODRINTH`, `url` commence par `https://cdn.modrinth.com/`.
  - `test_server_only_mod_is_left_out` : `client_side: unsupported` →
    `included is False`.
  - `test_disabled_jar_is_ignored` : `x.jar.disabled` absent des `items`.
  - `test_unknown_jar_is_joined` : non trouvé → `BY_HAND`, `url is None`,
    `included and not locked`.
  - `test_fabric_server_side_jar_is_left_out` : jar Fabric
    `environment: server` inconnu de Modrinth → `included is False`.
  - `test_modpack_players_files_are_added` : pack gardé avec un fichier
    `env {client: required, server: unsupported}` → item `PACK` inclus ;
    un fichier du pack déjà dans `mods/` n'apparaît qu'une fois.
  - `test_modrinth_unreachable` : `post` lève `UnavailableError` →
    `modrinth_reachable is False`, tous `included and not locked`.
  - `test_players_files` (dans `test_modpacks.py`) : `client-overrides/`
    gagne sur `overrides/`, `overrides/mods/x.jar` exclu, `../` refusé
    (`modpack_unsafe_path`).
- [ ] **Step 2 :** `uv run pytest tests/unit/test_mod_share.py tests/unit/test_modpacks.py -q` — Expected : FAIL (module absent).
- [ ] **Step 3 :** implémenter `RemoteJson.post`, `players_files`, `share_view`.
- [ ] **Step 4 :** mêmes tests — Expected : PASS ; `ruff check`, `mypy src tests` OK.
- [ ] **Step 5 : Commit** `feat(mod-share): list the mods the players need [skip ci]`

### Task 2 : Préparation des fichiers

**Files :**
- Modify : `backend/src/minecontrol/services/mod_share.py`,
  `backend/src/minecontrol/core/paths.py` (`shares_dir` =
  `cache_dir / "shares"`)
- Test : `backend/tests/unit/test_mod_share_files.py`

**Interfaces :**
- Consumes : `ShareView`, `ShareItem`, `players_files` (Task 1).
- Produces :
  ```python
  class ShareFormat(StrEnum): MRPACK = "mrpack"; ZIP = "zip"
  class SharePhase(StrEnum): PREPARING = "preparing"; DONE = "done"; FAILED = "failed"
  @dataclass(frozen=True, slots=True)
  class ShareJob:
      server_id: str; format: ShareFormat; phase: SharePhase
      done_bytes: int; total_bytes: int; file_name: str | None
      error_code: str | None; error_message: str | None
      started_at: datetime; finished_at: datetime | None = None
  class ModSharer:
      def __init__(self, database: Database, layout: DataLayout, remote: RemoteJson,
                   client: httpx2.Client, *, clock: Callable[[], datetime] = utc_now) -> None
      def start(self, server: Server, format: ShareFormat, excluded: set[str]) -> ShareJob
      def job(self, server_id: str) -> ShareJob | None
      def file(self, server_id: str) -> Path        # share_not_ready otherwise
      def cleanup(self) -> None                      # 24 h, and all at startup
      def shutdown(self) -> None
  def write_mrpack(view: ShareView, items: list[ShareItem], server: Server, layout: DataLayout, target: Path) -> None
  def write_zip(view: ShareView, items: list[ShareItem], server: Server, layout: DataLayout,
                target: Path, download: Callable[[ShareItem, Path], None]) -> None
  ```
- Règles :
  - `start` refuse `excluded` contenant un mod `locked` (`share_locked_mod`,
    422) et une préparation en cours (`share_running`, 409) ; recalcule
    `share_view` au moment de préparer.
  - Noms : `<nom du serveur>-mods.mrpack` / `<nom du serveur>-mods.zip`,
    nom valide sous Windows (même nettoyage que l'export).
  - `.mrpack` : `formatVersion 1`, `game "minecraft"`, `name` « <serveur> —
    mods des joueurs », `versionId` = date `AAAA-MM-JJ`, `dependencies` :
    `minecraft` + `fabric-loader` / `neoforge` / `forge` (version installée) ;
    `MODRINTH` et `PACK` dans `files` (`path mods/<nom>`, `hashes`,
    `downloads [url]`, `fileSize`, `env {client: required|optional, server:
    unsupported}`) ; `BY_HAND` dans `overrides/mods/` ; overrides du pack
    d'origine dans `overrides/`. Relu par `read_modpack` avant d'être
    proposé (erreur → `share_invalid`).
  - `.zip` : `mods/<nom>` (jar copié depuis le serveur ; `PACK` téléchargé
    par `download_verified` sur `DOWNLOAD_HOSTS`, sha512), overrides à la
    racine, `LISEZMOI.txt` (jeu, loader et version, lien de l'installateur,
    étapes : installer le loader, lancer le jeu une fois avec ce profil,
    copier `mods/` et les autres dossiers dans `%APPDATA%\.minecraft`).
  - `done_bytes`/`total_bytes` avancent pendant les copies et
    téléchargements ; un échec efface le fichier partiel.

- [ ] **Step 1 : tests**
  - `test_mrpack_reads_back` : `read_modpack` sur le fichier produit ne lève
    rien ; `dependencies` attendues ; un `BY_HAND` est dans
    `overrides/mods/` ; un `SERVER_ONLY` et un exclu absents.
  - `test_zip_holds_jars_and_readme` : `mods/a.jar` identique au jar du
    serveur, `LISEZMOI.txt` contient `NeoForge 21.1.77` et
    `https://neoforged.net/`.
  - `test_zip_downloads_pack_files` : un item `PACK` est téléchargé par le
    faux `download` et rangé dans `mods/`.
  - `test_bad_download_leaves_nothing` : `download` lève
    `UnavailableError` → job `FAILED`, aucun fichier dans `shares_dir`.
  - `test_locked_mod_cannot_be_excluded` → `share_locked_mod`.
  - `test_second_start_conflicts` → `share_running`.
  - `test_cleanup_removes_old_files` : fichier de plus de 24 h effacé.
- [ ] **Step 2 :** `uv run pytest tests/unit/test_mod_share_files.py -q` — Expected : FAIL.
- [ ] **Step 3 :** implémenter.
- [ ] **Step 4 :** mêmes tests — Expected : PASS ; ruff, mypy OK.
- [ ] **Step 5 : Commit** `feat(mod-share): prepare the players' .mrpack and .zip [skip ci]`

### Task 3 : API

**Files :**
- Create : `backend/src/minecontrol/api/v1/share.py`,
  `backend/src/minecontrol/schemas/share.py`
- Modify : `backend/src/minecontrol/main.py` (`app.state.sharer`, cleanup
  au lancement, shutdown), routeur v1, `frontend/src/api/schema.ts`
  (`npm run -s api:types`)
- Test : `backend/tests/api/test_share_api.py`

**Interfaces :**
- Consumes : `share_view`, `ModSharer` (Tasks 1–2).
- Produces (tag `servers`) :
  - `GET /servers/{id}/share` → `ShareViewResponse` (champs de `ShareView`,
    `items[]` sans `sha1`/`sha512`/`url`).
  - `POST /servers/{id}/share` body `{format: "mrpack"|"zip", excluded:
    string[] (≤ 500)}` → 202 `ShareJobResponse`.
  - `GET /servers/{id}/share/job` → `ShareJobResponse` ou 404
    `share_not_started`.
  - `GET /servers/{id}/share/file` → `FileResponse` (nom du job,
    `application/x-modrinth-modpack+zip` ou `application/zip`) ; 409
    `share_not_ready`.
  - Serveur Vanilla/Paper → 409 `mods_not_supported` ; non installé → 409
    `server_not_installed` (codes existants).

- [ ] **Step 1 : tests** — vue d'un serveur NeoForge (Modrinth simulé) ;
  POST puis GET job jusqu'à `done` puis fichier 200 ; Paper → 409
  `mods_not_supported` ; `excluded` d'un mod verrouillé → 422
  `share_locked_mod` ; `file` avant préparation → 409 `share_not_ready`.
- [ ] **Step 2 :** `uv run pytest tests/api/test_share_api.py -q` — Expected : FAIL.
- [ ] **Step 3 :** implémenter, brancher, `npm run -s api:types`.
- [ ] **Step 4 :** tests — Expected : PASS ; ruff, mypy ; `npx tsc -b` OK.
- [ ] **Step 5 : Commit** `feat(mod-share): share API [skip ci]`

### Task 4 : Interface

**Files :**
- Create : `frontend/src/features/servers/plugins/ShareModsDialog.tsx`,
  `frontend/e2e/share-mods.spec.ts`
- Modify : `frontend/src/api/queries.ts` (`useModShare`,
  `useStartModShare`, `useModShareJob`), `frontend/src/api/client.ts`
  (messages des codes `share_*`), `ServerPlugins.tsx` (bouton « Partager
  avec les joueurs » pour les mods d'un serveur installé),
  `ModpackCard.tsx` (« Pour les joueurs » ouvre la fenêtre)

**Interfaces :**
- Consumes : routes de la Task 3, `PlayersBadge` existant.
- Produces : `ShareModsDialog({ server, open, onOpenChange })`.
- Comportement :
  - En-tête « Partager les mods avec les joueurs », ligne « <Loader>
    <version jeu> · loader <version> ».
  - Liste : case par mod (désactivée si `locked`), nom, `PlayersBadge`,
    « ajouté à la main (joint au pack, <taille>) » pour `by_hand` ; mods
    `server_only` grisés « serveur seulement (non inclus) » sans case.
  - Modrinth injoignable : `Notice` « Modrinth ne répond pas : vérifiez la
    liste, rien n'a été retiré automatiquement. »
  - Aucun mod inclus : « Les joueurs n'ont rien à installer. »
  - Deux boutons : « Pack pour launcher (.mrpack) · <taille> » (aide « Modrinth
    App, Prism Launcher… ») et « Mods pour Minecraft officiel (.zip) ·
    <taille> » (aide « Launcher officiel, avec le loader installé ») ; taille
    `.mrpack` = jars `by_hand` cochés + `overrides_bytes` + 4 Ko, `.zip` =
    tous les cochés + `overrides_bytes`.
  - Taille > 10 Mo : sous le bouton, « Plus de 10 Mo : Discord le refusera.
    Passez par un site d'envoi de gros fichiers (WeTransfer,
    Swisstransfer…). »
  - Clic : POST, barre d'avancement, puis téléchargement automatique
    (`<a download>` vers `/share/file`), comme `ExportDialog`.

- [ ] **Step 1 : tests e2e** (réponses simulées) : bouton visible sur un
  serveur NeoForge et absent sur Paper ; mod `required` coché et
  désactivé ; `server_only` affiché sans case ; Modrinth injoignable →
  message ; taille > 10 Mo → avertissement ; décocher un mod facultatif
  l'envoie dans `excluded` ; « Pour les joueurs » de la carte Modpack ouvre
  la fenêtre.
- [ ] **Step 2 :** `npx playwright test e2e/share-mods.spec.ts` — Expected : FAIL.
- [ ] **Step 3 :** implémenter.
- [ ] **Step 4 :** tests — Expected : PASS ; `npx tsc -b`, `npx eslint src e2e`,
  `npm run -s build`, `npm run -s check:contrast`, suite Playwright entière.
- [ ] **Step 5 : Commit** `feat(mod-share): share dialog in the Mods tab [skip ci]`

### Task 5 : Essai réel et documentation

**Files :**
- Create : `docs/adr/0037-partage-des-mods.md`
- Modify : `docs/adr/README.md`, `docs/adr/0025-modpacks-modrinth.md`
  (« Précisée par ADR 0037 » : le pack des joueurs), `docs/ROADMAP.md`
  (phase 30), `README.md` (section « Donner les mods à ses amis »),
  `docs/ARCHITECTURE.md` (service et routes)

- [ ] **Step 1 : essai réel** dans un dossier de données isolé
  (`MINECONTROL_DATA_DIR` temporaire, jamais les serveurs de l'utilisateur) :
  serveur Fabric de test installé (CLUF non accepté, serveur jamais
  démarré), un mod du catalogue (Fabric API) et un jar copié à la main ;
  préparer le `.mrpack` et le `.zip` par l'API ; relire le `.mrpack` avec
  `read_modpack`, vérifier le sha512 des jars du `.zip`. Dossier supprimé
  ensuite.
- [ ] **Step 2 :** suite backend complète — Expected : PASS.
- [ ] **Step 3 :** ADR 0037, index, ROADMAP, README, ARCHITECTURE.
- [ ] **Step 4 : Commit** `docs(mod-share): ADR 0037, roadmap and README [skip ci]`
