# FK coffres à crocheter et règles complètes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remplacer le coffre de ravitaillement et le module Paper par des coffres à crocheter lus dans la sauvegarde FK, visibles sur la carte, téléportables et éditables avec les icônes du client Minecraft local, et afficher toutes les règles du plugin avec leur valeur réelle.

**Architecture:** Backend : `fk_chests.py` (liste depuis `save.yml`, analyse SNBT, commandes `data get` / `item replace`), `fk_items.py` (catalogue et icônes lus dans le JAR client local), lecture des règles dans `fk_console.py`. Le service `FallenKingdom` orchestre console et verrous ; routes dans `api/v1/fallen_kingdom.py`. Frontend : `FkChests.tsx` (liste et marqueurs), `FkChestDialog.tsx` (grille et sélecteur créatif, repris de `FkInventory`/`FkCatalog`), règles enrichies.

**Tech Stack:** FastAPI, Pydantic, PyYAML (safe_load), zipfile ; React 19, TanStack Query, Playwright.

**Spec:** docs/superpowers/specs/2026-12-21-fk-coffres-regles-design.md

## Global Constraints

- Lecture et écriture du contenu : serveur en marche et Minecraft 1.17 ou plus ; liste et téléportation : toutes versions.
- Aucune image ni texte Mojang dans le dépôt, l'installateur ou les tests (tests : ZIP synthétique).
- Chemins du client construits par MineControl : `%APPDATA%\ModrinthApp\meta\versions\<version>*\*.jar` puis `%APPDATA%\.minecraft\versions\<version>\<version>.jar`.
- Identifiants d'objets `^[a-z0-9_]{1,64}$` ; 27 cases ; objets avec `components` ou `tag` = protégés, jamais écrits.
- Une requête de coffre à la fois par serveur, délai de réponse 3 s ; refus si le contenu a changé depuis l'ouverture.
- Textes publiés sans tiret cadratin ; commentaires de code en anglais ; commits `[skip ci]` avec la ligne Co-Authored-By.

## Review Focus

- Coffre vide : `data get ... Items` répond « Found no elements matching Items » ; attendu : 27 cases vides, pas une erreur. (Task 3)
- Zone non chargée (« That position is not loaded ») : erreur `fk_chest_unloaded` avec message proposant la téléportation. (Task 3)
- Ligne de chat imitant la réponse (`<Bob> 0, 134, 45 has the following block data: ...`) : ignorée. (Task 3)
- Version du client absente du PC : catalogue vide signalé, l'éditeur reste utilisable par identifiant. (Task 4)
- Sauvegarde FK absente (serveur jamais démarré) : liste vide et règles « valeur inconnue », pas d'erreur 500. (Tasks 2 et 5)

---

### Task 1: Retirer le coffre de ravitaillement et le module MineControlFK

**Files:**
- Delete: `paper/Steward.java`, `paper/plugin.yml`, `scripts/build_fk.py`, `backend/src/minecontrol/services/fk_steward.py`, `frontend/src/features/servers/fk/FkSteward.tsx`
- Modify: `start.cmd`, `scripts/app.cmd`, `scripts/dev.cmd`, `installer/build_installer.py` (lignes `build_fk.py`), `backend/src/minecontrol/services/fk_events.py` (Reward, Prize, Spot, evaluate, fair_spot, PrizeStatus, Drop, `SessionEvents.drop`), `fallen_kingdom.py` (prize, cancel_prize, steward, marqueurs), `fk_console.py` (`receive`/`forget`/MCFK, `take_marker`/mcfk_), `api/v1/fallen_kingdom.py`, `schemas/fallen_kingdom.py` (`prize`, `can_drop`), `FkEvents.tsx`, `FallenKingdomTab.tsx`, `queries/fallenKingdom.ts`, `client.ts`, `schema.ts` (régénéré)
- Test: `backend/tests/unit/test_fk_workshop.py`, `test_fallen_kingdom_api.py`, `frontend/e2e/server-fk.spec.ts` (retirer les cas prize et module)

**Interfaces:**
- Produces: `SessionEvents` sans `drop` ; `FkView` sans `prize`, `can_drop`, module. Garder `FkInventory.tsx`/`FkCatalog.tsx` pour la Task 6 (non importés entre-temps si nécessaire).

- [ ] **Step 1:** Supprimer et nettoyer ; `git grep -n -i "prize\|steward\|mcfk\|build_fk\|MineControlFK"` ne renvoie plus que la doc d'historique (ADR 0048, 0050, CHANGELOG).
- [ ] **Step 2:** `uv run ruff check . && uv run mypy src tests && uv run pytest -q tests/unit/test_fk_workshop.py tests/unit/test_fallen_kingdom_api.py` : PASS. `npx tsc -b` : OK.
- [ ] **Step 3:** Commit `refactor(fk): drop the supply chest and the Paper adapter [skip ci]`.

### Task 2: Liste des coffres à crocheter depuis la sauvegarde FK

**Files:**
- Create: `backend/src/minecontrol/services/fk_chests.py`
- Modify: `fallen_kingdom.py`, `api/v1/fallen_kingdom.py`, `schemas/fallen_kingdom.py`
- Test: `backend/tests/unit/test_fk_chests.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) LockedChest(key: str, x: int, y: int, z: int, day: int, seconds: int, name: str, state: str)` ; `read_chests(text: str, world: str) -> list[LockedChest]` ; `load_chests(directory: Path) -> list[LockedChest]` (monde actif via `fk_maps.world_name`, taille max comme `load_save`) ; `FallenKingdom.chests(sid) -> list[LockedChest]` ; route `GET /servers/{id}/fk/chests -> list[LockedChest]`.

- [ ] **Step 1: tests**

```python
SAVE = """
FkPI:
  LockedChestsManager:
    LockedChests:
      0-134-45:
        Loc: {World: FK_a, x: 0, y: 134, z: 45}
        State: LOCKED
        Time: 30
        Day: 2
        Name: CoffreJour2
      9-70-9:
        Loc: {World: autre, x: 9, y: 70, z: 9}
        State: LOCKED
        Time: 5
        Day: 1
        Name: Ailleurs
Game: {State: BEFORE_STARTING}
"""

def test_chests_of_the_active_world_only() -> None:
    assert read_chests(SAVE, "FK_a") == [LockedChest("0-134-45", 0, 134, 45, 2, 30, "CoffreJour2", "LOCKED")]

def test_world_name_is_case_insensitive() -> None:
    assert len(read_chests(SAVE, "fk_A")) == 1

@pytest.mark.parametrize("bad", ["Day: -1", "Day: x", "Time: 99999", "Name: ''"])
def test_invalid_entries_are_skipped(bad: str) -> None:  # replace the matching line of the first chest
    ...  # first chest dropped, no exception

def test_missing_or_broken_save_gives_no_chests(tmp_path: Path) -> None:
    assert load_chests(tmp_path) == []
```

- [ ] **Step 2:** `uv run pytest tests/unit/test_fk_chests.py -q` : FAIL (module absent).
- [ ] **Step 3:** Implémenter. Bornes : x, z dans ±30 000 000, y dans -2048..4096, jour 1..999, durée 0..86 400, nom 1 à 32 caractères sans contrôle ni `§`, état `LOCKED|UNLOCKED|UNLOCKING` sinon `LOCKED`.
- [ ] **Step 4:** Test API dans `test_fallen_kingdom_api.py` : `GET /fk/chests` sur un serveur FK avec `plugins/FallenKingdom/save.yml` écrit → 1 coffre. PASS.
- [ ] **Step 5:** Commit `feat(fk): list lock chests from the plugin save [skip ci]`.

### Task 3: Lire, écrire un coffre et s'y téléporter par la console

**Files:**
- Modify: `fk_chests.py`, `fk_console.py` (attente d'une ligne), `fallen_kingdom.py`, `fk_commands.py`, API, schemas
- Test: `backend/tests/unit/test_fk_chests.py`, `test_fallen_kingdom_api.py`

**Interfaces:**
- Consumes: `LockedChest`, `FallenKingdom.chests`.
- Produces:
  - `ChestSlot(item: str, amount: int, protected: bool)` (Pydantic, strict) ; `ChestContent(token: str, slots: list[ChestSlot | None])` (27).
  - `parse_items(snbt: str) -> list[ChestSlot | None]` (lève `InvalidChestData`).
  - `answer(line: str, x: int, y: int, z: int) -> str | None` : SNBT, `""` pour « Found no elements matching Items », `"unloaded"`, `"not_container"`, sinon `None`.
  - `read_command(x, y, z) -> str` = `data get block X Y Z Items` ; `write_commands(x, y, z, before, after) -> list[str]` ; `fk.teleport(player, x, y, z) -> str` = `tp <p> X.5 Y+1 Z.5`.
  - `FkTracker.expect(sid: str, match: Callable[[str], str | None]) -> queue.Queue[str]` et `FkTracker.cancel(sid, inbox)`.
  - Service : `open_chest(sid, key) -> ChestContent`, `save_chest(sid, key, content: ChestContent) -> ChestContent`, `chest_tp(sid, key) -> None`.
  - Routes : `POST /fk/chests/{key}/open`, `PUT /fk/chests/{key}`, `POST /fk/chests/{key}/tp` ; `key` `^-?\d{1,8}--?\d{1,4}--?\d{1,8}$`.
  - Erreurs : `fk_chest_unloaded`, `fk_chest_missing`, `fk_chest_changed`, `fk_chest_busy`, `fk_chest_version` (< 1.17), `fk_chest_timeout`, `server_not_running`, `game_master_offline`.

- [ ] **Step 1: tests**

```python
def test_parse_items_modern_and_legacy() -> None:
    slots = parse_items('[{Slot: 13b, count: 32, id: "minecraft:dark_oak_log"}, {Count: 3b, Slot: 0b, id: "minecraft:golden_apple"}]')
    assert slots[13] == ChestSlot(item="dark_oak_log", amount=32, protected=False)
    assert slots[0] == ChestSlot(item="golden_apple", amount=3, protected=False)
    assert slots.count(None) == 25

def test_custom_items_are_protected() -> None:
    s = parse_items('[{Slot: 1b, count: 1, id: "minecraft:diamond_sword", components: {"minecraft:enchantments": {levels: {"minecraft:sharpness": 5}}}}]')
    assert s[1] and s[1].protected

@pytest.mark.parametrize("bad", ["[{Slot: 27b, count: 1, id: \"minecraft:x\"}]", "[{Slot: 1b}]", "{", "[" * 64])
def test_bad_data_is_refused(bad: str) -> None:
    with pytest.raises(InvalidChestData): parse_items(bad)

def test_answer_lines() -> None:
    p = "[13:00:00 INFO]: "
    assert answer(p + "0, 134, 45 has the following block data: []", 0, 134, 45) == "[]"
    assert answer(p + "Found no elements matching Items", 0, 134, 45) == ""
    assert answer(p + "That position is not loaded", 0, 134, 45) == "unloaded"
    assert answer(p + "<Bob> 0, 134, 45 has the following block data: []", 0, 134, 45) is None
    assert answer(p + "1, 134, 45 has the following block data: []", 0, 134, 45) is None

def test_write_commands_only_changed_unprotected_slots() -> None:
    before = [None] * 27; before[0] = ChestSlot(item="stone", amount=1, protected=True)
    after = list(before); after[3] = ChestSlot(item="tnt", amount=4, protected=False); after[0] = None
    assert write_commands(0, 134, 45, before, after) == ["item replace block 0 134 45 container.3 with minecraft:tnt 4"]
```

Tests service (faux `send_internal` qui pousse la réponse dans `tracker.line`) : ouverture renvoie 27 cases et un jeton ; enregistrement avec un coffre modifié entre-temps → `fk_chest_changed` et aucune commande `item replace` ; version 1.16.5 → `fk_chest_version` ; aucune réponse → `fk_chest_timeout` (délai injecté à 0,1 s) ; téléportation maître absent → `game_master_offline`, présent → commande `tp Lenular91 0.5 135 45.5`.

- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implémenter. Analyseur SNBT borné (profondeur 16, 64 Kio) : composés, listes, chaînes `"`/`'`, nombres suffixés `b s l f d`, tableaux `[B;`/`[I;`/`[L;`. Jetons d'ouverture en mémoire (32 max par serveur, `secrets.token_hex(12)`), contenu lu associé. `save_chest` : relecture, comparaison au contenu du jeton, commandes, relecture finale renvoyée.
- [ ] **Step 4:** PASS, plus `ruff`, `mypy`.
- [ ] **Step 5:** Commit `feat(fk): open, fill and visit lock chests from the console [skip ci]`.

### Task 4: Catalogue et icônes depuis le client Minecraft local

**Files:**
- Create: `backend/src/minecontrol/services/fk_items.py`
- Modify: API, schemas
- Test: `backend/tests/unit/test_fk_items.py`

**Interfaces:**
- Produces: `find_client(version: str, roots: Sequence[Path]) -> Path | None` ; `ItemInfo(id: str, name: str, category: Literal["construction","outils","combat","nourriture","ressources","redstone","divers"], stack: int)` ; `Catalog.items(version) -> list[ItemInfo]` ; `Catalog.icon(version, id) -> bytes | None` (cache LRU 2048 icônes, 4 catalogues) ; routes `GET /fk/items?version=` et `GET /fk/items/{version}/{id}.png` (`version` `^[0-9a-z.\-]{1,32}$`, `Cache-Control: private, max-age=3600`).

- [ ] **Step 1: tests** avec un ZIP synthétique (`models/item/golden_apple.json` → `layer0: minecraft:item/golden_apple` + PNG 16×16 généré par Pillow ; `models/item/oak_planks.json` → parent `minecraft:block/oak_planks` → `textures.all`) :
  - `find_client("1.21.1", [root])` trouve `ModrinthApp/meta/versions/1.21.1-0.20.1/1.21.1-0.20.1.jar` et ignore `1.21.11`.
  - `items` contient `golden_apple` (catégorie nourriture, pile 64) et `oak_planks` (construction) ; `diamond_sword` pile 1 ; `ender_pearl` pile 16.
  - Noms : `fr_fr.json` présent dans l'index d'assets → « Pomme dorée » ; sinon `en_us.json` ; sinon l'id.
  - `icon` renvoie des octets PNG ; id inconnu ou `../x` → `None`.
  - Aucun client → `items == []`.
- [ ] **Step 2:** FAIL. **Step 3:** Implémenter (racines par défaut depuis `%APPDATA%` ; jamais de chemin reçu de l'API). **Step 4:** PASS. **Step 5:** Commit `feat(fk): item catalogue and icons from the local Minecraft client [skip ci]`.

### Task 5: Toutes les règles avec leur valeur réelle

**Files:**
- Modify: `fk_console.py` (`read_rules`), `fk_commands.py` (nouvelles règles), `fallen_kingdom.py`, schemas
- Test: `backend/tests/unit/test_fk_rules_save.py`

**Interfaces:**
- Produces: `read_rules(text: str) -> dict[str, object]` (clés MineControl : `pvpCap`, `dayDuration` en minutes = ticks / 1200 arrondi, `creeperSpawn/Drop/Tnt` décodés de `ChargedCreepers` sur 3 chiffres chacun, `pauseAfterDay/Capture` depuis `AutoPause`, `verticalLimit`, `globalChatPrefix`, `allowedBlocks: list[str]`, `disabledPotions: list[str]`, `chestsRoom: {captureTime, coreHealth, regeneration, regenerationPerAlly, offset, enabled}`) ; `FkView.plugin_rules: dict[str, object] | None` (None si sauvegarde illisible). Nouvelles `RuleSpec` éditables : `verticalLimit` (int 0..320, divers) seulement si la commande `fk rules verticalLimit` est confirmée dans le JAR FK (`scratchpad/fkjar/fk.jar`) ; sinon lecture seule.
- [ ] **Step 1: tests** sur l'extrait réel du serveur de test : `DayDuration: 24000` → `dayDuration == 20` ; `ChargedCreepers: 10050001` → 10, 50, 1 ; `EndCap: 1` → `endCap == 1` ; `AllowedBlocks` liste ; YAML cassé → `{}`.
- [ ] **Step 2:** FAIL. **Step 3:** Implémenter. **Step 4:** PASS. **Step 5:** Commit `feat(fk): show every plugin rule with its saved value [skip ci]`.

### Task 6: Interface coffres et règles

**Files:**
- Create: `frontend/src/features/servers/fk/FkChests.tsx`, `FkChestDialog.tsx`
- Modify: `FkEvents.tsx`, `FkMap.tsx` (marqueurs coffres, clic), `FkRules` (fichier des règles existant), `queries/fallenKingdom.ts`, `client.ts` (messages des nouvelles erreurs), `schema.ts` (régénéré) ; supprimer `FkInventory.tsx`, `FkCatalog.tsx` une fois repris
- Test: `frontend/e2e/server-fk.spec.ts`

**Interfaces:**
- Consumes: routes des Tasks 2 à 5.
- Produces: onglet Événements = déclaration + carte avec marqueurs + liste ; fenêtre du coffre (grille 3 × 9 avec `<img src="/api/v1/fk/items/{version}/{id}.png">` et repli case colorée + nom, quantités, sélecteur : recherche, 7 catégories, clic ou glisser, quantité bornée à la pile, vider, « Se téléporter », « Relire », « Enregistrer ») ; règles : valeur réelle affichée, « valeur du plugin » si non modifiée, sections lecture seule.
- [ ] **Step 1: tests Playwright** (routes simulées) : la liste affiche « CoffreJour2 · jour 2 · 30 s · 0 134 45 » ; clic → dialogue avec 27 cases et l'icône `dark_oak_log` ×32 ; ajout `golden_apple` ×3 en case 1 puis « Enregistrer » envoie `PUT` avec la case 1 ; réponse `fk_chest_unloaded` affiche le message proposant la téléportation ; « Se téléporter » appelle `/tp` ; règles : « Jour d'ouverture de l'End » affiche 1 et « valeur du plugin » ; plus aucune section « Coffre de ravitaillement ».
- [ ] **Step 2:** FAIL. **Step 3:** Implémenter. **Step 4:** `npx tsc -b`, `npx eslint src e2e scripts`, `npm run -s check:contrast`, Playwright complet : PASS. **Step 5:** Commit `feat(fk): lock chests on the map with a Minecraft-like editor and full rules [skip ci]`.

### Task 7: Documentation et vérification finale

**Files:** `docs/GUIDE.md`, `docs/adr/0050-organisation-fk.md` (remplacer la partie module), `docs/adr/0048-*` (note de retrait du ravitaillement), `CHANGELOG.md`, `docs/ROADMAP.md`.

- [ ] **Step 1:** Mettre à jour ; `git grep -c "—"` sur ces fichiers = 0.
- [ ] **Step 2:** Suites complètes backend (ruff, format, mypy, pytest) et frontend : PASS.
- [ ] **Step 3:** Commit `docs(fk): lock chests and complete rules [skip ci]`.
- [ ] **Step 4:** Vérification réelle sur le serveur de test, avec accord : format de `data get block 0 134 45 Items`, ouverture, ajout d'un objet, téléportation.
