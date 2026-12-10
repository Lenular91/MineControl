# Identité du serveur (icône et MOTD) – plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** une icône `server-icon.png` et un MOTD en couleurs sur deux lignes,
réglables à la création et ensuite, avec aperçu de la liste Multijoueur.

**Architecture :** le backend réencode toute image reçue en PNG 64 × 64 avec
Pillow dans le dossier du serveur (le fichier est la source de vérité,
`icon_version` dans `ServerResponse`) et accepte un MOTD de deux lignes. Le
frontend recadre l'image, envoie le carré, et édite le MOTD avec des codes
`&` convertis en `§`, une bibliothèque pure (`lib/motd.ts`) faisant
l'analyse, la largeur et le centrage.

**Tech Stack :** FastAPI, Pillow (déjà présent), React, Playwright.

**Spec :** `docs/superpowers/specs/2026-12-10-identite-serveur-design.md`

## Global Constraints

- Icône : `<dossier du serveur>/server-icon.png`, PNG RGBA 64 × 64 sans
  métadonnées, 5 Mo reçus au plus ; formats décodés par Pillow (PNG, JPEG,
  WebP, GIF première image).
- Codes erreur : `icon_not_found` (404), `invalid_icon` (422),
  `icon_too_large` (413).
- MOTD : 2 lignes au plus, 256 caractères au plus (codes compris), seul
  contrôle accepté `\n` ; codes valides `0-9 a-f k-o r`.
- Largeur de la zone MOTD : 270 px ; largeur par défaut d'un caractère 6 px
  (avec l'espacement), +1 px en gras.
- Pas de police, logo ou bloc de Minecraft ; pas de faux nombre de joueurs.
- Textes en français ; `check:contrast` vert ; commits avec `[skip ci]`.

## Review Focus

1. Un fichier qui n'est pas une image, une « bombe » de décompression ou un
   GIF animé : refusé proprement (422) ou première image, jamais un crash ni
   un fichier écrit à moitié. → Task 1 (`test_rejects_not_an_image`,
   `test_decompression_bomb`, `test_gif_first_frame`).
2. `&` qui n'est pas un code (« Tom & Jerry », `&z`) : laissé tel quel, jamais
   transformé en `§`. → Task 3 (`toSection keeps a lone ampersand`).
3. MOTD de 3 lignes ou avec `\r` collé depuis Windows : 3 lignes refusées,
   `\r\n` ramené à `\n`. → Task 2 (`test_motd_crlf_normalized`,
   `test_motd_three_lines`).
4. Icône envoyée puis serveur exporté/importé : le fichier suit le dossier.
   → Task 1 (`test_icon_in_export`).
5. Création réussie mais envoi de l'icône en échec : le serveur existe, un
   message le dit, l'utilisateur peut réessayer dans Réglages. → Task 5
   (e2e « icon upload failure keeps the server »).

---

### Task 1 : Icône côté backend

**Files :**
- Create : `backend/src/minecontrol/services/server_icon.py`,
  `backend/src/minecontrol/api/v1/server_icon.py`,
  `backend/tests/unit/test_server_icon.py`
- Modify : `api/v1/__init__.py` (routeur), `schemas/servers.py`
  (`ServerResponse.icon_version`)

**Interfaces :**
- Produces :
  - `ICON_NAME = "server-icon.png"`, `ICON_SIZE = 64`,
    `MAX_ICON_BYTES = 5 * 1024 * 1024`, `MAX_ICON_PIXELS = 40_000_000`
  - `make_icon(data: bytes) -> bytes` (PNG 64 × 64 ; `RuleViolationError
    invalid_icon`)
  - `icon_version(server_dir: Path) -> int | None` (`st_mtime_ns`)
  - `save_icon(server_dir: Path, data: bytes) -> None` (atomique : fichier
    temporaire puis `rename_with_retry`), `delete_icon(server_dir) -> None`
  - `GET|PUT|DELETE /api/v1/servers/{id}/icon` ; PUT lit le corps en flux
    comme `files.upload_file`, 413 `icon_too_large` au-delà de 5 Mo, renvoie
    le `ServerResponse`.
  - `ServerResponse.icon_version: int | None`

- [ ] **Step 1 : tests** — `test_png_resized_to_64` (PNG 300 × 200 → 64 × 64
  RGBA, recadré au centre), `test_small_pixel_art_nearest` (16 × 16 deux
  couleurs → 64 × 64 sans couleur intermédiaire), `test_metadata_dropped`
  (JPEG avec EXIF → PNG sans `exif`), `test_gif_first_frame`,
  `test_rejects_not_an_image` (422 `invalid_icon`), `test_decompression_bomb`
  (en-tête 20 000 × 20 000 → 422), `test_too_large` (5 Mo + 1 → 413),
  `test_put_get_delete` (PUT → `icon_version` non nul, GET renvoie
  `image/png`, DELETE 204 puis GET 404 `icon_not_found`),
  `test_manual_icon_recognized` (fichier posé à la main → `icon_version`),
  `test_running_server_accepts_icon`, `test_icon_in_export`.
- [ ] **Step 2 :** FAIL ; implémenter (Pillow `Image.MAX_IMAGE_PIXELS`
  limité localement, `Image.open` + `seek(0)` + `convert("RGBA")`,
  `ImageOps.fit` pour le carré, `NEAREST` si le côté source ≤ 64 sinon
  `LANCZOS`, `save(format="PNG")` sans `pnginfo`) ; PASS ; ruff, mypy.
- [ ] **Step 3 : Commit** `feat(identity): server icon [skip ci]`

### Task 2 : MOTD sur deux lignes côté backend

**Files :**
- Modify : `services/servers.py` (`MAX_MOTD_LENGTH = 256`, validation du
  MOTD à part de `_clean_text`), `schemas/servers.py` (`max_length=256`
  pour création et modification)
- Test : `backend/tests/unit/test_server_motd.py`

**Interfaces :**
- Produces : `clean_motd(value: str) -> str` dans `services/servers.py` :
  `\r\n` et `\r` → `\n`, espaces de fin de ligne retirés (pas ceux de début :
  le centrage en dépend), 2 lignes au plus, 256 caractères au plus, aucun
  autre caractère de contrôle ; `RuleViolationError invalid_motd`.

- [ ] **Step 1 : tests** — `test_motd_two_lines_written` (création avec
  `"§6§lMon Serveur\n§aSurvie"` → `server.properties` contient
  `motd=§6§lMon Serveur\n§aSurvie` tel que l'écriture
  existante l'échappe, relu à l'identique), `test_motd_three_lines` (422
  `invalid_motd`), `test_motd_crlf_normalized`, `test_motd_256`
  (256 acceptés, 257 refusés), `test_motd_leading_spaces_kept`,
  `test_motd_tab_refused`.
- [ ] **Step 2 :** FAIL ; implémenter ; PASS ; ruff, mypy ; tests existants
  du MOTD (`test_server_service.py`, `test_server_create_api.py`) verts.
- [ ] **Step 3 : Commit** `feat(identity): two-line MOTD with colour codes [skip ci]`

### Task 3 : Bibliothèque MOTD du frontend

**Files :**
- Create : `frontend/src/lib/motd.ts`, `frontend/e2e/motd-lib.spec.ts`
  (tests purs, import relatif `../src/lib/motd`)

**Interfaces :**
- Produces :
  - `MOTD_COLORS: readonly { code: string; name: string; hex: string }[]`
    (16 entrées, couleurs officielles : `0` noir `#000000` … `f` blanc
    `#FFFFFF`, noms français)
  - `MOTD_STYLES` : `k` brouillé, `l` gras, `m` barré, `n` souligné,
    `o` italique, `r` réinitialiser
  - `toSection(text: string): string` (`&x` valide → `§x`),
    `fromSection(text: string): string`
  - `interface MotdSegment { text: string; color: string; bold: boolean;
    italic: boolean; underline: boolean; strike: boolean; obfuscated:
    boolean }` ; `parseMotdLine(line: string): MotdSegment[]` (une couleur
    remet les styles à zéro, `§r` remet tout au blanc gris `#AAAAAA` par
    défaut du MOTD)
  - `lineWidth(line: string): number` (px, codes ignorés, gras +1)
  - `MOTD_WIDTH = 270`, `centerMotd(text: string): string` (espaces de 4 px
    devant chaque ligne, sans toucher une ligne déjà plus large)

- [ ] **Step 1 : tests** — `toSection keeps a lone ampersand`
  (`"Tom & Jerry &z"` inchangé, `"&6Or"` → `"§6Or"`, majuscules `&L`
  acceptées), aller-retour `fromSection(toSection(x)) === x`, segments de
  `"&6&lA&rB"`, `lineWidth("iii") < lineWidth("WWW")`, gras plus large,
  `centerMotd` d'une ligne courte → écart gauche/droite ≤ 4 px, ligne
  plus large que 270 inchangée.
- [ ] **Step 2 :** FAIL ; implémenter (table des largeurs : 6 par défaut,
  2 pour `!.,:;'|i`, 3 pour `` `l ``, 4 pour `I t [ ] " *` et espace,
  5 pour `f k < > ( ) { }` ; à corriger si l'essai en jeu le montre) ;
  PASS ; `tsc`, `eslint`.
- [ ] **Step 3 : Commit** `feat(identity): MOTD parsing, width and centring [skip ci]`

### Task 4 : Éditeur de MOTD et aperçu

**Files :**
- Create : `frontend/src/features/servers/identity/MotdEditor.tsx`,
  `MotdPreview.tsx`
- Modify : `create/SettingsStep.tsx` (le champ MOTD devient l'éditeur,
  utilisé ainsi par l'assistant, les modpacks et Réglages), `create/form.ts`
  (`MAX_MOTD = 256`, validation 2 lignes, `toRequest`/`toUpdate` envoient
  `toSection`, `formFromServer` lit `fromSection`)
- Test : `frontend/e2e/motd.spec.ts`

**Interfaces :**
- Consumes : Task 3.
- Produces : `MotdEditor({ value, onChange, onBlur, serverName, maxPlayers,
  iconUrl, error })`, `MotdPreview({ motd, serverName, maxPlayers, iconUrl })`
  (`motd` en codes `§`).

- [ ] **Step 1 : e2e** — deux lignes saisies, bouton rouge + gras insère
  `&c&l` au curseur, l'aperçu montre le texte en `rgb(255, 85, 85)` et en
  gras, « Centrer » ajoute des espaces, avertissement « sera coupée dans
  Minecraft » sur une ligne trop longue, la création envoie
  `motd: "§c§lSalut\n§aSurvie"`, Réglages relit `&` et renvoie les `§`.
- [ ] **Step 2 :** FAIL ; implémenter (`&k` animé seulement sans
  `prefers-reduced-motion`) ; PASS ; `tsc`, `eslint`, contraste.
- [ ] **Step 3 : Commit** `feat(identity): MOTD editor with live preview [skip ci]`

### Task 5 : Choix de l'icône

**Files :**
- Create : `frontend/src/features/servers/identity/IconPicker.tsx`
  (recadreur carré : glisser, zoom, aperçu 64 px ; produit un PNG 256 × 256
  par `canvas`), `ServerIconCard.tsx` (onglet Réglages : changer, retirer,
  « visible au prochain démarrage » si le serveur tourne)
- Modify : `api/queries.ts` (`useUploadIcon`, `useDeleteIcon`, URL
  `/api/v1/servers/{id}/icon?v={icon_version}`), `CreateServerPage.tsx` et
  `modpack/CreateModpackServerPage.tsx` (icône gardée dans l'état, envoyée
  après la création), `ServerLogo.tsx` (icône si `icon_version`), aperçu du
  MOTD (icône réelle)
- Test : `frontend/e2e/server-icon.spec.ts`

**Interfaces :**
- Consumes : Task 1 (routes, `icon_version`), Task 4 (`MotdPreview.iconUrl`).

- [ ] **Step 1 : e2e** — choisir une image, recadrer, créer : PUT de
  l'icône après le POST du serveur ; « icon upload failure keeps the
  server » (PUT 422 → message, serveur créé, lien vers Réglages) ; carte
  Réglages : changer, retirer (DELETE), mention serveur lancé ; liste des
  serveurs : `ServerLogo` montre l'image quand `icon_version` existe, le
  logo du logiciel sinon.
- [ ] **Step 2 :** FAIL ; implémenter ; PASS ; suite Playwright entière,
  build, contraste.
- [ ] **Step 3 : Commit** `feat(identity): server icon in the wizard and settings [skip ci]`

### Task 6 : Essai réel et documentation

**Files :**
- Create : `docs/adr/0040-identite-du-serveur.md`
- Modify : `docs/adr/README.md`, ADR 0036 (« Précisée par »),
  `docs/ROADMAP.md` (phase 33), `README.md`, `docs/ARCHITECTURE.md`

- [ ] **Step 1 : essai réel** (dossier isolé, port libre, CLUF accepté pour
  ce seul serveur, accord donné pour la phase 33) : Vanilla 26.3, icône et
  MOTD deux lignes en couleurs ; lire le statut par le ping du protocole
  Minecraft (petit script Python de test, hors dépôt) : `favicon` =
  `data:image/png;base64,…` de 64 × 64, `description` avec les couleurs ;
  tout supprimer.
- [ ] **Step 2 :** suite backend complète — PASS.
- [ ] **Step 3 :** docs ; commit `docs(identity): ADR 0040, roadmap and README [skip ci]`.
