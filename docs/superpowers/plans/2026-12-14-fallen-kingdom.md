# Fallen Kingdom, phase 1 : plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** créer un serveur Fallen Kingdom depuis MineControl et le piloter en maître du jeu (équipes, bases, règles, partie).

**Architecture:** le plugin FallenKingdom (Modrinth, non modifié) fait le jeu ; MineControl garde la configuration voulue dans une table `fk_games`, l'applique par des commandes `/fk` envoyées avec `Lifecycle.send_internal`, et lit l'état de la partie dans la console (un `ConsoleListener`). La logique pure (tailles, répartitions, commandes, lecture des lignes) vit dans des modules sans base ni réseau.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy, Alembic, pytest ; React 19, TS 6, TanStack Query, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-14-fallen-kingdom-design.md`

## Global Constraints

- Le plugin FallenKingdom n'est ni modifié ni livré : téléchargé depuis Modrinth (`fallenkingdom`, SHA-512 vérifié).
- OldCombatMechanics vient de Hangar (`OldCombatMechanics`, SHA-256 vérifié).
- Aucune écriture dans `plugins/FallenKingdom/` sauf `config.yml` si l'essai (tâche 1) l'exige pour la langue ; jamais `save.yml`.
- Noms d'équipes : `^[A-Za-z0-9_]{1,16}$`. Pseudos : `^[A-Za-z0-9_]{3,16}$`. Rien d'autre n'entre dans une commande.
- Bordure : `clamp(300 + 100 × joueurs, 500, 2000)` ; bases sur un cercle de rayon `0,3 × côté` ; joueurs prévus 2 à 40 ; équipes 2 à min(8, N).
- Modèles de règles : Classique (pvpCap 2, netherCap 3, tntCap 4, endCap 5, dayDuration 20), Rapide (pvpCap 1, netherCap 2, tntCap 2, endCap 3, dayDuration 10).
- Couleurs par défaut, dans l'ordre : Rouge, Bleu, Vert, Jaune, Violet, Orange, Cyan, Rose.
- Jamais d'acceptation automatique de l'EULA ; essais réels seulement sur un serveur de test isolé (`MINECONTROL_DATA_DIR`), avec l'accord de l'utilisateur.
- Commits : un par tâche, fichiers nommés, sujet terminé par `[skip ci]`, ligne `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Pas de Prettier. Pas de « — » dans les textes publiés.
- Interface en français ; commentaires de code en anglais.

## Review Focus

1. Un pseudo ou un nom d'équipe avec espace, `;`, `/` ou retour à la ligne : refusé en 422, aucune commande envoyée (tâche 3 et tâche 7).
2. « Préparer », « Placer les bases » ou une action de partie avec le serveur arrêté : erreur claire `server_not_running`, rien d'envoyé (tâche 7).
3. « Aller à la base » sans maître du jeu connecté : erreur `game_master_offline`, rien d'envoyé (tâche 7).
4. « Préparer » après le début de la partie (état lu `started` ou plus) : refusé `game_started` (tâche 7).
5. « Rejouer » serveur lancé, ou sans sauvegarde « Avant la partie » : refusé, rien restauré (tâche 7).

---

### Task 1: Essai réel du plugin (serveur de test isolé)

Pas de code produit. Il fixe deux décisions que les tâches suivantes lisent dans le registre.

**Files:**
- Modify: `docs/superpowers/specs/2026-12-14-fallen-kingdom-design.md` (section « Résultats de l'essai » ajoutée à la fin)

Fait le 14 décembre 2026 : voir « Résultats de l'essai » dans la spec.

- [x] **Step 1:** Demander à l'utilisateur l'accord pour accepter l'EULA de serveurs de test isolés (Paper 26.4 et Paper 1.8.8). Sans accord : s'arrêter.
- [x] **Step 2:** Avec un MineControl isolé (`MINECONTROL_DATA_DIR` dans le scratchpad, port libre), créer un Paper 26.4 et un Paper 1.8.8 (Java 8), y déposer le jar FallenKingdom 2.24.10 de Modrinth (et OldCombatMechanics sur le 26.4), démarrer.
- [x] **Step 3:** Envoyer depuis la console : `fk lang fr` (ou la forme que le plugin attend, voir `commands/lang`), `fk team create Rouge`, `fk team setColor Rouge red`, `fk rules pvpCap 2`, `fk team list`. Noter les réponses exactes et la syntaxe correcte des couleurs.
- [x] **Step 4:** Avec un client connecté (l'utilisateur, ou à défaut vérifier uniquement l'erreur renvoyée) : `spreadplayers 100 100 0 1 false <pseudo>` puis `execute as <pseudo> at <pseudo> run fk team setBase Rouge 15` sur 26.4. Noter si la base est créée.
- [x] **Step 5:** Lire la configuration générée d'OldCombatMechanics : clé qui donne le combat 1.8 à tous sans choix par joueur.
- [x] **Step 6:** Écrire les résultats dans la spec (section « Résultats de l'essai ») et dans le registre : `Ruling: placement auto = <oui/non par version>`, `Ruling: OCM config = <fichier, clés>`, `Ruling: langue = <commande ou config.yml>`. Supprimer le dossier de test.
- [x] **Step 7:** Commit de la spec.

### Task 2: Carte et répartitions (`fk_layout`)

**Files:**
- Create: `backend/src/minecontrol/services/fk_layout.py`
- Test: `backend/tests/unit/test_fk_layout.py`

**Interfaces:**
- Produces: `border_side(players: int) -> int` ; `base_spots(side: int, teams: int) -> list[tuple[int, int]]` ; `pregen_radius(side: int) -> int` (une valeur de `pregen.RADII`) ; `TeamSplit(sizes: tuple[int, ...], label: str, even: bool)` ; `team_splits(players: int) -> list[TeamSplit]` ; `MIN_PLAYERS = 2`, `MAX_PLAYERS = 40`, `MAX_TEAMS = 8`.

- [ ] **Step 1: Tests**

```python
def test_border_side_follows_players_and_is_clamped():
    assert border_side(2) == 500
    assert border_side(10) == 1300
    assert border_side(40) == 2000

def test_base_spots_are_on_a_circle_at_equal_angles():
    assert base_spots(1000, 2) == [(300, 0), (-300, 0)]
    spots = base_spots(1000, 4)
    assert spots == [(300, 0), (0, 300), (-300, 0), (0, -300)]

def test_pregen_radius_covers_half_the_side():
    assert pregen_radius(1300) == 1000
    assert pregen_radius(2000) == 1000
    assert pregen_radius(2001) == 2000

def test_splits_for_ten_players():
    labels = [s.label for s in team_splits(10)]
    assert labels[:3] == ["5v5", "4v3v3", "3v3v2v2"]
    assert next(s for s in team_splits(10) if s.label == "5v5").even
    assert "2v2v2v2v2" in labels

def test_no_split_below_two_players_or_above_eight_teams():
    assert team_splits(1) == []
    assert max(len(s.sizes) for s in team_splits(40)) == 8
```

- [ ] **Step 2:** `cd backend; uv run pytest tests/unit/test_fk_layout.py -q` : FAIL (module absent).
- [ ] **Step 3:** Implémenter. Angles : `2π·i/teams` à partir de l'axe +x, `round()` sur x et z. Tailles : réparties à un près, les plus grandes d'abord ; libellé `"v".join(sizes)`.
- [ ] **Step 4:** Même commande : PASS.
- [ ] **Step 5:** Commit `feat(fk): map size, base spots and team splits [skip ci]`.

### Task 3: Commandes et règles (`fk_commands`)

**Files:**
- Create: `backend/src/minecontrol/services/fk_commands.py`
- Test: `backend/tests/unit/test_fk_commands.py`

**Interfaces:**
- Produces:
  - `valid_team(name: str) -> str`, `valid_player(name: str) -> str` : lèvent `RuleViolationError("invalid_team_name" | "invalid_player_name", …)`.
  - `RuleSpec(name: str, kind: Literal["day", "minutes", "bool", "int"], group: Literal["calendrier", "assauts", "combat", "divers"], label: str, minimum: int | None, maximum: int | None)` ; `RULES: dict[str, RuleSpec]` couvrant pvpCap, tntCap, netherCap, endCap, dayDuration, deepPause, friendlyFire, tntJump, enderpearlAssault, netherAssault, eternalDay, respawnAtHome, privateChests, bucketAssault, blastProofBase, healthBelowName, chestLimit, captureRate, deathLimit.
  - `PRESETS: dict[str, dict[str, int | bool]]` avec `"classique"` et `"rapide"` (valeurs des contraintes globales).
  - `rule_command(name: str, value: int | bool) -> str` (valide nom et bornes).
  - Constructeurs (chaîne sans `/`) : `team_create(team)`, `team_remove(team)`, `team_color(team, color)`, `add_player(player, team)`, `op(player)`, `whitelist_add(player)`, `border(side)` → `list[str]` (`worldborder center 0 0`, `worldborder set <side>`), `spread(player, x, z)`, `set_base_typed(team, radius, block)` (ce que le MJ tape, avec `/`), `base_link(player, team, radius, block) -> str` (`tellraw <player> <json>` : préfixe « [MineControl] » violet, texte « Cliquez ici pour poser la base de l'équipe <team> » souligné, `click_event` {action run_command, command} et `clickEvent` {action run_command, value} avec la commande typée), `ocm_reload()`, `game(action: Literal["start", "pause", "resume", "stop"])`, `lang_fr()` (= `fk lang set fr`).
  - `force_old_combat(config_text: str) -> str | None` : remplace la ligne `__default__:` de `worlds` par `  __default__: [ "old" ]` ; `None` si déjà fait ou si la ligne manque.
  - `DEFAULT_TEAMS: list[tuple[str, str]]` : (nom, couleur plugin) dans l'ordre des contraintes globales.

- [ ] **Step 1: Tests**

```python
@pytest.mark.parametrize("bad", ["", "a b", "x;op me", "Rouge/", "é", "a" * 17, "R\nstop"])
def test_bad_team_names_are_refused(bad):
    with pytest.raises(RuleViolationError):
        valid_team(bad)

@pytest.mark.parametrize("bad", ["ab", "a b", "Lenular91;", "x" * 17])
def test_bad_player_names_are_refused(bad):
    with pytest.raises(RuleViolationError):
        valid_player(bad)

def test_rule_command_checks_bounds():
    assert rule_command("pvpCap", 2) == "fk rules pvpCap 2"
    assert rule_command("deepPause", False) == "fk rules deepPause false"
    with pytest.raises(RuleViolationError):
        rule_command("dayDuration", 0)
    with pytest.raises(RuleViolationError):
        rule_command("unknownRule", 1)

def test_presets_use_known_rules_only():
    assert PRESETS["classique"] == {"pvpCap": 2, "netherCap": 3, "tntCap": 4, "endCap": 5, "dayDuration": 20}
    assert PRESETS["rapide"] == {"pvpCap": 1, "netherCap": 2, "tntCap": 2, "endCap": 3, "dayDuration": 10}

def test_base_commands():
    assert spread("Lenular91", 300, -12) == "spreadplayers 300 -12 0 1 false Lenular91"
    link = base_link("Lenular91", "Rouge", 15, None)
    assert link.startswith("tellraw Lenular91 ") and "\n" not in link
    payload = json.loads(link.removeprefix("tellraw Lenular91 "))
    assert payload[-1]["click_event"] == {"action": "run_command", "command": "/fk team setBase Rouge 15"}
    assert payload[-1]["clickEvent"] == {"action": "run_command", "value": "/fk team setBase Rouge 15"}
    assert set_base_typed("Rouge", 15, "stone_bricks") == "/fk team setBase Rouge 15 stone_bricks"
    assert border(1300) == ["worldborder center 0 0", "worldborder set 1300"]
```

- [ ] **Step 2:** `uv run pytest tests/unit/test_fk_commands.py -q` : FAIL.
- [ ] **Step 3:** Implémenter ; bloc de mur validé par `^[a-z_]{1,40}$`. Bornes : caps 1 à 99, dayDuration 1 à 120, chestLimit 0 à 1000, captureRate 1 à 100, deathLimit 0 à 99.
- [ ] **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(fk): fk command builders and rule catalogue [skip ci]`.

### Task 4: État de la partie lu dans la console (`fk_console`)

**Files:**
- Create: `backend/src/minecontrol/services/fk_console.py`
- Test: `backend/tests/unit/test_fk_console.py`

**Interfaces:**
- Produces: `FkPhase(StrEnum)` : `unknown`, `starting`, `started`, `finished` ; `FkLive(phase: FkPhase, day: int | None, opened: frozenset[str], eliminated: tuple[str, ...], captured: tuple[tuple[str, str], ...], winners: str | None)` ; `FkTracker` (implémente `ConsoleListener` : `begin`, `line`, `end`) avec `state(server_id: str) -> FkLive`, `on_ready: Callable[[str], None] | None` appelé à la ligne `Done (`. `opened` contient `pvp`, `assault`, `nether`, `end`.

- [ ] **Step 1: Tests** (lignes réelles, codes `§` inclus)

```python
def feed(tracker, *lines):
    tracker.begin("s1")
    for line in lines:
        tracker.line("s1", f"[18:00:00] [Server thread/INFO]: {line}")

def test_day_and_openings():
    t = FkTracker()
    feed(t, "§2La partie commence, bonne chance à tous !", "§bJour 2", "§cLe pvp est désormais actif !")
    s = t.state("s1")
    assert (s.phase, s.day, s.opened) == (FkPhase.STARTED, 2, frozenset({"pvp"}))

def test_capture_elimination_and_victory():
    t = FkTracker()
    feed(t, "§dL'équipe §cRouge§d a capturé la salle des coffres de l'équipe §9Bleu§d.", "Steve§4 est éliminé !")
    s = t.state("s1")
    assert s.captured == (("Rouge", "Bleu"),) and s.eliminated == ("Steve",)

def test_unknown_without_recognised_line_and_reset_on_begin():
    t = FkTracker()
    feed(t, "Some other line")
    assert t.state("s1").phase is FkPhase.UNKNOWN
    feed(t, "§bJour 3")
    t.begin("s1")
    assert t.state("s1").day is None

def test_ready_callback():
    seen = []
    t = FkTracker(); t.on_ready = seen.append
    feed(t, 'Done (3.549s)! For help, type "help"')
    assert seen == ["s1"]
```

- [ ] **Step 2:** FAIL. **Step 3:** Implémenter (retirer `§.`/`&.`, motifs tirés des messages français de la spec ; « Victoire » via `broadcast.victory.subtitle` « Gagnants : X »). Thread-safe (verrou). **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(fk): read the game state from the console [skip ci]`.

### Task 5: Table `fk_games` et migration 0020

**Files:**
- Modify: `backend/src/minecontrol/db/models.py`
- Create: `backend/src/minecontrol/db/migrations/versions/20261214_0020_fk_games.py`
- Test: `backend/tests/unit/test_models.py`, `backend/tests/unit/test_database.py` (suivre les tests existants de migration)

**Interfaces:**
- Produces: `FkCombat(StrEnum)`: `modern`, `modern_old_combat`, `legacy` ; modèle `FkGame` (`__tablename__ = "fk_games"`) : `server_id` PK FK `servers.id` ondelete CASCADE, `combat`, `expected_players` (CHECK 2..40), `border_side` (CHECK 500..2000), `game_master: str | None`, `teams: list[dict]` (JSON : `{name, color, players: [str], x, z, radius, block}`), `rules: dict[str, int | bool]` (JSON), `rules_pending: bool`, `prepared_teams: list[str]` (JSON), `pregame_backup_id: str | None` (FK `backups.id` ondelete SET NULL), `created_at`. Relation `Server.fk_game` (cascade, comme `modpack`).

- [ ] **Step 1:** Tests : création d'une ligne, suppression en cascade avec le serveur, CHECK refusant 1 joueur, migration 0019 → 0020 puis retour. **Step 2:** FAIL. **Step 3:** Implémenter. **Step 4:** PASS + `uv run pytest tests/unit/test_database.py tests/unit/test_models.py -q`.
- [ ] **Step 5:** Commit `feat(fk): fk_games table (migration 0020) [skip ci]`.

### Task 6: Création d'un serveur FK

**Files:**
- Modify: `backend/src/minecontrol/schemas/servers.py` (`ServerCreateRequest.fallen_kingdom: FkCreate | None`, `ServerRead.fallen_kingdom: FkSummary | None`)
- Modify: `backend/src/minecontrol/api/v1/servers.py`, `backend/src/minecontrol/services/server_installs.py`, `backend/src/minecontrol/services/performance_mods.py` (entrées `FALLEN_KINGDOM`, `OLD_COMBAT`)
- Test: `backend/tests/unit/test_fk_create.py` (sur le modèle de `test_pregen_create.py`)

**Interfaces:**
- Consumes: `border_side`, `pregen_radius` (tâche 2) ; `FkGame`, `FkCombat` (tâche 5) ; registre tâche 1 (config OCM).
- Produces: `FkCreate(combat: FkCombat, expected_players: int)` ; `FkSummary(combat: FkCombat, expected_players: int, border_side: int)` ; `ServerInstaller.start(..., fallen_kingdom: FkCombat | None = None)`.

- [ ] **Step 1: Tests**
  - `test_fk_requires_paper` : `software="fabric"` avec `fallen_kingdom` → 422 `fk_needs_paper`.
  - `test_legacy_requires_1_8_8` : `combat="legacy"` et version `26.4` → 422 `fk_legacy_version`.
  - `test_fk_create_records_game_and_settings` : 201 ; `FkGame` avec `border_side == 1300` pour 10 joueurs ; `max_players == 10` ; `white-list=true` dans `server.properties` après installation.
  - `test_fk_plugin_failure_fails_install` : catalogue sans version FK → job `failed` code `fk_plugin_unavailable`.
  - `test_old_combat_installed_only_when_chosen` : `modern` n'installe pas OCM, `modern_old_combat` l'installe et écrit sa configuration (tâche 1).
  - `test_server_read_has_fk_summary` : `GET /api/v1/servers/{id}` renvoie `fallen_kingdom.combat`.
- [ ] **Step 2:** FAIL. **Step 3:** Implémenter ; le plugin passe par `install_addons` (Modrinth) ; OCM par le catalogue Hangar et `PluginInstaller` ; leur échec lève `ServiceError("fk_plugin_unavailable", …)`. Pré-génération demandée avec `pregen_radius(border_side)` si Chunky existe. **Step 4:** PASS ; `uv run pytest tests/unit/test_optimized_create.py tests/unit/test_pregen_create.py -q` toujours vert.
- [ ] **Step 5:** `npm run api:types` (frontend) puis commit `feat(fk): create a Fallen Kingdom server [skip ci]` (inclure `frontend/src/api/schema.ts`).

### Task 7: Service et API du maître du jeu

**Files:**
- Create: `backend/src/minecontrol/services/fallen_kingdom.py`, `backend/src/minecontrol/schemas/fallen_kingdom.py`, `backend/src/minecontrol/api/v1/fallen_kingdom.py`
- Modify: `backend/src/minecontrol/main.py` (tracker dans `ConsoleHub(listeners=…)`, `on_ready`), `backend/src/minecontrol/api/v1/__init__.py` (router)
- Test: `backend/tests/unit/test_fallen_kingdom.py`, `backend/tests/unit/test_fallen_kingdom_api.py`

**Interfaces:**
- Consumes: tâches 2, 3, 4, 5 ; `Lifecycle.send_internal` ; liste des joueurs connectés (service `players`) ; `BackupManager` (création « Avant la partie », restauration).
- Produces, routes sous `/api/v1/servers/{server_id}/fk` :
  - `GET ""` → `FkView(summary, game_master, teams, rules, rules_pending, splits: list[TeamSplit], live: FkLive, has_pregame_backup: bool)`
  - `PUT "/teams"` (`FkTeamsUpdate(game_master: str | None, teams: list[FkTeam])`), `POST "/teams/split"` (`{sizes: list[int]}` → équipes par défaut, joueurs non placés), `POST "/teams/shuffle"`
  - `PUT "/players"` (`{expected_players: int}`, 2 à 40) → recalcule `border_side`, met `Server.max_players` et `max-players` à jour, garde les bases déplacées à la main, agrandit le rayon de pré-génération si `pregen_radius(border_side)` dépasse l'actuel
  - `PUT "/rules"` (`{rules: dict}`), `POST "/rules/preset"` (`{preset: "classique" | "rapide"}`)
  - `POST "/prepare"` → `list[FkStep(label: str, ok: bool, detail: str | None)]`
  - `POST "/bases/{team}/go"` → `{command: str}` : téléporte le MJ (`spread`), lui envoie le lien cliquable (`base_link`), renvoie la commande à taper
  - `POST "/game/{action}"` (`start` fait d'abord la sauvegarde), `POST "/replay"` (`{confirm: str}` = nom du serveur)

- [ ] **Step 1: Tests** (lifecycle et sauvegardes simulés, comme `test_pregen_controller.py`)
  - `test_prepare_sends_commands_in_order` : langue, `worldborder`, `op`, `whitelist add`, `team remove` des `prepared_teams`, `team create`, `setColor`, `addPlayer`, règles.
  - `test_prepare_refused_when_stopped` → 409 `server_not_running`, aucune commande.
  - `test_prepare_refused_after_start` : tracker en `started` → 409 `game_started`.
  - `test_go_to_base_needs_game_master_online` → 409 `game_master_offline`, rien d'envoyé.
  - `test_go_to_base_sends_spread_then_link_and_returns_command`.
  - `test_prepare_forces_old_combat` : serveur `modern_old_combat`, `config.yml` d'OCM avec `__default__: [ "old", "new" ]` → réécrit `[ "old" ]`, `ocm reload` envoyé ; serveur `modern` : fichier non touché.
  - `test_rules_pending_applied_on_ready` : PUT règles serveur arrêté → `rules_pending`; `on_ready` → commandes envoyées, drapeau retiré.
  - `test_start_makes_pregame_backup_first`.
  - `test_replay_refused_when_running_or_without_backup`.
  - `test_invalid_names_rejected_422` (Review Focus 1).
  - `test_expected_players_change_anytime` : 10 → 16 : `border_side` 1300 → 1900, `max_players` 16, propositions recalculées, base modifiée à la main conservée ; 1 ou 41 → 422.
  - `test_fk_routes_404_on_classic_server`.
- [ ] **Step 2:** FAIL. **Step 3:** Implémenter (pas de champ `placement` : le lien et la commande servent toutes les versions). **Step 4:** PASS + suite backend complète (voir tâche 10).
- [ ] **Step 5:** `npm run api:types` puis commit `feat(fk): game master service and API [skip ci]`.

### Task 8: Création côté interface

**Files:**
- Modify: `frontend/src/features/servers/create/CreateServerPage.tsx`, `VersionStep.tsx`, `SettingsStep.tsx`, `ConfirmStep.tsx`, `form.ts`
- Test: `frontend/e2e/create-fk-server.spec.ts`

- [ ] **Step 1: Tests** : carte « Fallen Kingdom » visible ; choix « Récent », « Récent, combat 1.8 », « Ancien (1.8.8) » (ce dernier fixe la version 1.8.8 et masque la liste) ; champ « Joueurs prévus » (2 à 40, message hors bornes) ; le récapitulatif montre combat et taille de carte ; la requête envoyée contient `fallen_kingdom: {combat, expected_players}` et `software: "paper"`.
- [ ] **Step 2:** `npx playwright test e2e/create-fk-server.spec.ts --reporter=line` : FAIL. **Step 3:** Implémenter (logiciel Paper imposé, case optimisée masquée). **Step 4:** PASS ; `create-server.spec.ts` et `create-modpack-server.spec.ts` toujours verts.
- [ ] **Step 5:** Commit `feat(fk): Fallen Kingdom in the create wizard [skip ci]`.

### Task 9: Onglet « Fallen Kingdom »

**Files:**
- Modify: `frontend/src/features/servers/serverTabs.ts` (onglet `fk`, libellé « Fallen Kingdom », présent seulement si `server.fallen_kingdom`), `frontend/src/features/servers/ServerPage.tsx`, `frontend/src/api/queries.ts`
- Create: `frontend/src/features/servers/fk/FallenKingdomTab.tsx`, `FkTeamsCard.tsx`, `FkBasesCard.tsx`, `FkRulesCard.tsx`, `FkGameCard.tsx`
- Test: `frontend/e2e/server-fk.spec.ts`, `frontend/e2e/server-tabs.spec.ts`

- [ ] **Step 1: Tests**
  - onglet absent sur un serveur classique, présent sur un serveur FK ;
  - 10 joueurs : propositions « 5v5 » et « 2v2v2v2v2 » ; choisir « 5v5 » crée Rouge et Bleu ; déplacer un joueur ;
  - maître du jeu choisi, exclu des équipes ;
  - « Joueurs prévus » modifiable dans l'onglet : passer de 10 à 12 change les propositions (« 6v6 » apparaît) et la taille de carte affichée ;
  - bases : coordonnées proposées affichées, modifiables ; « Aller à la base » appelle `POST /bases/{team}/go`, affiche la consigne « Cliquez le lien dans votre chat », la commande et un bouton Copier ;
  - règles : modèle « Classique » remplit les champs, « Appliquer » envoie `PUT /rules` ; serveur arrêté : badge « À appliquer au démarrage » ;
  - partie : « Lancer » (confirmation), « Pause », « Reprendre », « Arrêter la partie » (confirmation), « Rejouer » (saisie du nom) ; état en direct « Jour 2 · PvP actif » ; « État inconnu » sans données ;
  - états chargement, vide, erreur (réponse 409 affichée en français).
- [ ] **Step 2:** FAIL. **Step 3:** Implémenter avec les composants existants (cartes, `ConfirmByName`, styles des autres onglets). **Step 4:** PASS ; `npx tsc -b`, `npx eslint src e2e scripts`, `npm run -s check:contrast`.
- [ ] **Step 5:** Commit `feat(fk): game master tab [skip ci]`.

### Task 10: Documentation et vérification complète

**Files:**
- Create: `docs/adr/0042-fallen-kingdom.md`
- Modify: `docs/adr/README.md`, `docs/ROADMAP.md` (phase 34), `docs/ARCHITECTURE.md`, `docs/GUIDE.md` (section « Créer un Fallen Kingdom »), `README.md` et `README.fr.md` (ligne du tableau des fonctions), `CHANGELOG.md` (`[Unreleased]`)

- [ ] **Step 1:** Écrire l'ADR (décision : piloter le plugin par la console, ni modifié ni livré ; trois combats ; placement auto ou guidé selon l'essai ; état lu en console) et les docs, sans « — ».
- [ ] **Step 2:** Suite backend : `uv run ruff check . && uv run ruff format --check . && uv run mypy src tests && uv run pytest -q -p no:cacheprovider` : tout vert.
- [ ] **Step 3:** Frontend : `npx tsc -b`, `npx eslint src e2e scripts`, `npx playwright test --reporter=line`, `npm run -s build`, `npm run -s check:contrast` : tout vert.
- [ ] **Step 4:** Essai réel de bout en bout sur un serveur de test isolé (26.4 combat 1.8) : création, préparer, règles, lancer, pause, reprendre, arrêter, rejouer. Noter le résultat dans le registre.
- [ ] **Step 5:** Commit `docs(fk): ADR 0042, guide, roadmap [skip ci]` et push de la branche.
