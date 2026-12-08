# Statistiques des joueurs — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un onglet « Statistiques » (records, classement, fiche d'un joueur) avec trois périodes (Total, Ce mois-ci, Cette semaine) et les noms en français.

**Architecture:**
- **Lecture :** `world/stats/<uuid>.json` est lu et ramené à une forme commune (catégorie → identifiant → valeur).
- **Historique :** des photos quotidiennes compressées sont prises en base (`player_stat_snapshots`) et donnent les périodes et la courbe du temps de jeu.
- **Noms :** ils viennent de la traduction officielle `fr_fr.json`, trouvée par l'`assetIndex` de la version et vérifiée par sha1, ainsi que des traductions des jars de mods.

**Tech Stack:** Python (json, zlib, zipfile), SQLAlchemy et Alembic, FastAPI, React, Recharts.

**Spec:** `docs/superpowers/specs/2026-12-08-statistiques-joueurs-design.md`

## Global Constraints

- **Fichiers lus** (seulement dans le dossier du serveur, avec `resolve_within`) :
  - `<serveur>/<level-name>/stats/<uuid>.json`, avec `level-name` lu dans `server.properties` (défaut `world`) ;
  - seuls les noms d'UUID valides sont lus ;
  - un fichier de plus de 5 Mo ou illisible est ignoré et compté.
- **Pseudos :** lus dans `usercache.json`, sinon les 8 premiers caractères de l'UUID. **Dernière connexion :** date de modification du fichier de stats.
- **Unités :**
  - temps en ticks (20/s) : `minecraft:play_time`, ou `minecraft:play_one_minute` avant la 1.17 ;
  - distances en cm : toutes les clés `custom` qui finissent par `_one_cm`.
- **Chiffres du classement :**
  - temps de jeu ;
  - morts (`minecraft:deaths`) ;
  - mobs tués (somme de `killed`) ;
  - blocs minés (somme de `mined`) ;
  - distance (somme des `*_one_cm`).
- **Records :**
  - le plus présent, le plus de morts, le mineur, le chasseur, l'explorateur ;
  - les diamants minés (`minecraft:diamond_ore` + `minecraft:deepslate_diamond_ore`) ;
  - jamais décernés à zéro.
- **Format avant 1.13** (clés à plat), ramené à la forme commune :
  - `stat.mineBlock.<id>` → `minecraft:mined`, `stat.craftItem.` → `crafted`, `stat.useItem.` → `used`, `stat.breakItem.` → `broken`, `stat.pickup.` → `picked_up`, `stat.drop.` → `dropped` ;
  - `stat.killEntity.<Nom>` → `killed`, `stat.entityKilledBy.<Nom>` → `killed_by` ;
  - les autres `stat.<camelCase>` → `custom`, en snake_case (`stat.playOneMinute` → `minecraft:play_one_minute`, `stat.deaths` → `minecraft:deaths`, `stat.walkOneCm` → `minecraft:walk_one_cm`).
- **Traduction :**
  - index trouvé par l'`assetIndex` (url sur `piston-meta.mojang.com`, sha1) ;
  - fichier `minecraft/lang/fr_fr.json` sur `https://resources.download.minecraft.net/<h[:2]>/<h>`, sha1 vérifié ;
  - l'hôte est ajouté à `TRUSTED_HOSTS` ;
  - mis en cache par sha1 (`remote.get`, `max_age=None`).
- **Clés de traduction :** `block.minecraft.<id>` puis `item.minecraft.<id>` ; `entity.minecraft.<id>` ; `stat.minecraft.<id>`. Pour un mod, mêmes formes avec son espace de noms.
- **Repli :** l'identifiant sans espace de noms, `_` remplacé par une espace et une majuscule au début, avec le marqueur `translated: false`.
- **Historique** (migration `0015`) :
  - table `player_stat_snapshots(id, server_id FK CASCADE, uuid, taken_at UTCDateTime, data LargeBinary zlib)`, unique `(server_id, uuid, taken_at)` ;
  - photo seulement si le fichier a changé depuis la dernière photo du joueur ;
  - prise une fois par jour pendant que le serveur tourne, à chaque arrêt, et au lancement de MineControl ;
  - début de semaine : lundi 00:00 ; début de mois : le 1er à 00:00, à l'heure du PC.
- **Base d'une période :**
  - dernière photo du joueur au plus tard au début de la période ;
  - sinon zéro si l'historique du serveur commence avant le début de la période ;
  - sinon la première photo du joueur, avec `history_since` signalé ;
  - une valeur actuelle plus petite que sa base est prise telle quelle.
- **Langue :** textes visibles en français ; code et commentaires en anglais.
- **Commits :** se terminent par `[skip ci]` et la ligne `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Monde recréé** (stats plus petites que la photo) : période égale au total actuel, jamais négative. → Tâche 2 `test_world_reset_takes_the_current_value`.
2. **Fichier de stats corrompu** ou énorme : ignoré, les autres joueurs s'affichent. → Tâche 1 `test_broken_and_huge_files_are_skipped`.
3. **Hors ligne** (pas de traduction) : la page marche, avec les noms de repli. → Tâche 3 `test_offline_falls_back_to_readable_ids`.
4. **Serveur jamais lancé**, ou version avant 1.7.2 : réponse vide avec sa raison, pas d'erreur. → Tâche 4 `test_no_stats_reason`.
5. **Fichier nommé `../x.json`** ou non-UUID dans `stats` : jamais lu. → Tâche 1 `test_only_uuid_files_are_read`.

---

### Task 1: Lecture des statistiques

**Files:**
- Create: `backend/src/minecontrol/services/player_stats.py`
- Test: `backend/tests/unit/test_player_stats.py`

**Interfaces — Produces:**
- `Stats = dict[str, dict[str, int]]` (catégorie → identifiant → valeur ; catégories avec espace de noms : `minecraft:mined`, …).
- `@dataclass PlayerFile(uuid: str, name: str, last_seen: datetime, stats: Stats)`.
- `@dataclass StatsRead(players: list[PlayerFile], skipped: int)`.
- `read_stats(server_dir: Path) -> StatsRead` : un dossier absent donne des joueurs vides.
- `normalize(document: dict[str, object]) -> Stats` : les deux formats.
- `stats_mtime(server_dir: Path) -> dict[str, float]` : uuid → date de modification, pour décider des photos.
- `@dataclass Summary(play_ticks, deaths, mobs_killed, blocks_mined, distance_cm, diamonds: int)` et `summarize(stats: Stats) -> Summary`.

- [ ] **Step 1: Tests qui échouent**

```python
def test_reads_modern_stats_with_names(): ...   # usercache → "Alex", last_seen = mtime
def test_old_flat_format_is_normalized(): ...   # stat.mineBlock.minecraft.stone → mined/minecraft:stone ; stat.playOneMinute
def test_unknown_player_gets_short_uuid(): ...
def test_level_name_is_followed(): ...          # level-name=monde → monde/stats
def test_broken_and_huge_files_are_skipped(): ... # skipped == 2, l'autre joueur présent
def test_only_uuid_files_are_read(): ...
def test_summary(): ...  # play_time 72000 → play_ticks ; walk_one_cm+swim_one_cm ; diamond+deepslate_diamond
def test_summary_before_1_17_uses_play_one_minute(): ...
```

- [ ] **Step 2 à 4:** faire échouer, implémenter, puis ruff, mypy, pytest → PASS.
- [ ] **Step 5: Commit** `feat(stats): read players' statistics files [skip ci]`

### Task 2: Historique

**Files:**
- Create: `backend/src/minecontrol/db/migrations/versions/20261208_0015_player_stat_snapshots.py`
- Modify: `backend/src/minecontrol/db/models.py` (`PlayerStatSnapshot`, relation `Server.stat_snapshots` avec cascade)
- Create: `backend/src/minecontrol/services/stat_history.py`
- Modify: `backend/src/minecontrol/main.py` (création, `exit_listeners`, photo au lancement, fil quotidien, arrêt)
- Test: `backend/tests/unit/test_stat_history.py`, `backend/tests/unit/test_models.py`

**Interfaces:**
- Consumes: `read_stats`, `stats_mtime`, `Stats`.
- Produces:
  - `class Period(StrEnum)` : `TOTAL`, `MONTH`, `WEEK` ;
  - `period_start(period, now: datetime) -> datetime | None` (heure locale, rendue en UTC) ;
  - `class StatHistory(database, layout, clock=utc_now)` avec :
    - `snapshot(server_id) -> int` : nombre de photos prises ;
    - `on_exit(server_id, reason)` ;
    - `snapshot_all()` ;
    - `start()` et `shutdown()` : un fil qui vérifie toutes les heures et prend la photo du jour des serveurs en marche ;
  - `baseline(server_id, uuid, start) -> tuple[Stats | None, datetime | None]` : la base et `history_since` ;
  - `subtract(current: Stats, base: Stats | None) -> Stats` ;
  - `daily_play(server_id, uuid, days=30) -> list[tuple[date, int]]` (ticks cumulés par jour).

- [ ] **Step 1: Tests qui échouent**

```python
def test_snapshot_only_when_changed(): ...
def test_week_starts_monday_local(): ...
def test_month_starts_on_the_first(): ...
def test_baseline_is_last_snapshot_before_start(): ...
def test_new_player_counts_from_zero(): ...
def test_history_started_after_period_start(): ...   # history_since = première photo
def test_world_reset_takes_the_current_value(): ...
def test_snapshot_on_exit(): ...
def test_daily_play_series(): ...
def test_snapshots_deleted_with_the_server(): ...
```

- [ ] **Step 2 à 4:** faire échouer, implémenter, puis ruff, mypy et toute la suite → PASS.
- [ ] **Step 5: Commit** `feat(stats): daily snapshots of players' statistics [skip ci]`

### Task 3: Noms en français

**Files:**
- Modify: `backend/src/minecontrol/services/catalog.py` : `VersionDetail.asset_index: AssetIndex | None` (url, sha1).
- Modify: `backend/src/minecontrol/services/remote.py` : `resources.download.minecraft.net` dans `TRUSTED_HOSTS`.
- Create: `backend/src/minecontrol/services/stat_names.py`
- Test: `backend/tests/unit/test_stat_names.py`

**Interfaces — Produces:**
- `class StatNames(remote, catalog)` avec :
  - `names(server_dir: Path, version_id: str) -> Translations | None` : `None` tant que ce n'est pas prêt ; chargement en arrière-plan, un seul à la fois par version ;
  - un repli hors ligne : `None`, puis `Translations` vide après l'échec.
- `class Translations` avec `label(category: str, stat_id: str) -> tuple[str, bool]` : (nom, traduit ou non).
- Traductions de mods : `mods/*.jar` → `assets/<ns>/lang/fr_fr.json`, sinon `en_us.json` (zip lu sans extraction, entrée limitée à 2 Mo).

- [ ] **Step 1: Tests qui échouent** (remote simulé)

```python
def test_french_names_from_the_official_file(): ...  # mined/minecraft:stone → "Pierre" ; killed_by/minecraft:creeper → "Creeper"
def test_item_fallback_after_block(): ...
def test_custom_stat_name(): ...                     # stat.minecraft.jump → "Sauts"
def test_mod_names_from_its_jar(): ...
def test_offline_falls_back_to_readable_ids(): ...  # ("Deepslate diamond ore", False)
def test_wrong_sha1_is_refused(): ...
```

- [ ] **Step 2 à 4:** ruff, mypy, pytest → PASS.
- [ ] **Step 5: Commit** `feat(stats): French names from the official translation [skip ci]`

### Task 4: API

**Files:**
- Create: `backend/src/minecontrol/api/v1/stats.py`, `backend/src/minecontrol/schemas/stats.py`
- Modify: `backend/src/minecontrol/api/v1/__init__.py`, `backend/src/minecontrol/main.py` (`app.state.stat_names`)
- Test: `backend/tests/unit/test_stats_api.py`

**Routes :**

| Route | Réponse |
|---|---|
| `GET /api/v1/servers/{id}/stats?period=total\|month\|week` | `{period, history_since, names_ready, skipped, reason, totals: Summary, records: [{kind, player_uuid, player_name, value}], players: [{uuid, name, last_seen, summary}]}` |
| `GET /api/v1/servers/{id}/stats/players/{uuid}?period=…` | `{uuid, name, last_seen, period, history_since, summary, categories: [{category, items: [{id, label, translated, value}]}], daily_play: [{day, ticks}]}` ; 404 `player_not_found` |

- `reason` : `null`, `no_players` (aucun fichier) ou `version_too_old` (avant 1.7.2, par la date de sortie de la version).
- Un `uuid` invalide donne 422.
- Les `kind` des records : `play_time`, `deaths`, `blocks_mined`, `mobs_killed`, `distance`, `diamonds`.

- [ ] **Step 1: Tests qui échouent** : routes et périodes, `test_no_stats_reason`, 404 serveur et joueur, uuid invalide 422, records jamais à zéro.
- [ ] **Step 2 à 4:** ruff, mypy, pytest → PASS ; `npm run -s api:types`.
- [ ] **Step 5: Commit** `feat(stats): API of players' statistics [skip ci]`

### Task 5: Onglet « Statistiques »

**Files:**
- Create: `frontend/src/features/servers/stats/ServerStats.tsx`, `StatsRecords.tsx`, `StatsTable.tsx`, `PlayerStats.tsx`, `statFormat.ts`
- Modify:
  - `frontend/src/features/servers/serverTabs.ts` : `{ id: "statistiques", label: "Statistiques", icon: Trophy }` après « Joueurs » ;
  - `ServerPage.tsx` ;
  - `frontend/src/api/queries.ts` : `useServerStats(serverId, period)` et `usePlayerStats(serverId, uuid, period)`, rafraîchis toutes les 60 s quand le serveur tourne, et toutes les 5 s tant que `names_ready` est faux.
- Test: `frontend/e2e/server-stats.spec.ts`

**Contenu :**
- Période : boutons « Total », « Ce mois-ci », « Cette semaine », gardés dans l'adresse (`?periode=`).
- Records en tuiles. Classement trié par colonne, temps de jeu par défaut.
- Fiche (`?joueur=<uuid>`), avec « ← Classement » :
  - tuiles et courbe du temps de jeu (Recharts, une seule série) ;
  - sections repliables par catégorie, triées par valeur, avec barres proportionnelles ;
  - recherche sur le nom.
- `statFormat.ts` :
  - ticks → « 42 h 10 » ;
  - cm → « 312 m » ou « 3,1 km » ;
  - nombres au format `fr-FR` ;
  - titres des catégories : « Blocs minés », « Objets fabriqués », « Objets utilisés », « Objets cassés », « Objets ramassés », « Objets jetés », « Mobs tués », « Tué par », « Divers ».
- États :
  - chargement ;
  - « Aucune statistique : personne n'a encore joué sur ce serveur » ;
  - « Cette version de Minecraft (avant 1.7.2) n'enregistre pas de statistiques » ;
  - « Historique depuis le <date> » ;
  - erreur avec « Réessayer ».

- [ ] **Step 1: Tests e2e qui échouent** : records, tri par colonne, changement de période, fiche avec recherche et retour, état vide, version trop ancienne, historique court.
- [ ] **Step 2 à 4:** `tsc`, `eslint`, build, contrastes, Playwright → PASS.
- [ ] **Step 5: Commit** `feat(stats): statistics tab with records, ranking and player sheet [skip ci]`

### Task 6: Essai réel et documentation

- [ ] **Step 1:** sur un serveur de test local (jamais un serveur de l'utilisateur sans son accord), jouer ou simuler un fichier de stats, puis vérifier la traduction téléchargée et une photo.
- [ ] **Step 2:** ADR 0033. Mettre à jour `docs/adr/README.md`, `docs/ROADMAP.md` (phase 26), `README.md` et `docs/ARCHITECTURE.md`.
- [ ] **Step 3: Commit** `docs(stats): ADR 0033, roadmap and README for players' statistics [skip ci]`
