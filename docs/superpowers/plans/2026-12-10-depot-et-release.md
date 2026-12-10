# Dépôt propre et release 1.0.0 — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** un dépôt GitHub présentable (README anglais et français, licence,
changelog, guide) et une release `v1.0.0` avec un installateur à jour.

**Architecture :** documentation à la racine et dans `docs/` ; version
unique tirée de `backend/pyproject.toml`, recopiée dans
`frontend/package.json` et gardée par un test ; captures prises sur un
MineControl isolé ; installateur par `scripts\build-installer.cmd` ;
publication par `gh`.

**Tech Stack :** Markdown, Inno Setup, Playwright (captures), GitHub CLI.

**Spec :** `docs/superpowers/specs/2026-12-10-depot-et-release-design.md`

## Global Constraints

- Licence MIT, « Copyright (c) 2026 Lenular91 ».
- Version `1.0.0` (semver), tag `v1.0.0` sur le commit de fusion dans `main`.
- `README.md` en anglais, `README.fr.md` en français, liés entre eux ;
  `docs/GUIDE.md` en français.
- Aucune donnée inventée, aucun vrai serveur de l'utilisateur dans les
  captures ; CLUF accepté pour le seul serveur de test (accord donné), tout
  supprimé ensuite.
- Pas de logo Minecraft/Mojang, de bloc d'herbe ni de police de Minecraft.
- Aucune adresse e-mail de l'utilisateur dans un fichier publié.
- Connexion `gh auth login` faite par l'utilisateur ; tag poussé et release
  publiée seulement après son accord.
- Commits `[skip ci]`, fichiers ajoutés un par un, branche `release/1.0.0`.

## Review Focus

- Un lien relatif cassé dans les README (images, docs) : tous doivent
  pointer vers des fichiers existants — vérifié par un script en Task 4.
- Une version restée à 0.1.0 quelque part (backend, frontend, nom de
  l'installateur) — test en Task 1, nom du fichier vérifié en Task 5.
- L'installateur 1.0.0 qui ne démarre pas sur une installation neuve —
  essai réel en Task 5.
- Une capture qui montre un chemin personnel (`C:\Users\<nom>`) ou une
  adresse — relecture de chaque image en Task 3.
- Le README qui promet une fonction absente ou refusée (Bedrock, mises à
  jour automatiques) — relecture contre la ROADMAP en Task 4.

---

### Task 1 : Version 1.0.0

**Files :**
- Modify : `backend/pyproject.toml`, `backend/uv.lock`, `frontend/package.json`,
  `frontend/package-lock.json`
- Create : `backend/tests/unit/test_version.py`,
  `docs/adr/0041-versions-et-releases.md` ; Modify : `docs/adr/README.md`

**Interfaces :** Produces : version `1.0.0` lue par l'installateur
(`MineControl-Setup-1.0.0.exe`).

- [ ] **Step 1 : test** `test_frontend_version_matches_backend` : la
  version de `frontend/package.json` égale celle de `pyproject.toml` ;
  `test_version_is_1_0_0` : `importlib.metadata.version("minecontrol") == "1.0.0"`.
- [ ] **Step 2 :** lancer — FAIL (0.1.0).
- [ ] **Step 3 :** passer les deux fichiers à 1.0.0, `uv lock`,
  `npm install --package-lock-only` ; ADR 0041 : semver (majeure = rupture
  des données ou de l'API, mineure = fonction, correctif = bug), version
  unique dans `pyproject.toml`, tag `vX.Y.Z` sur `main`, release GitHub avec
  installateur et SHA-256, CHANGELOG tenu à chaque version.
- [ ] **Step 4 :** test PASS ; suite backend complète.
- [ ] **Step 5 :** commit `build(release): version 1.0.0 and ADR 0041 [skip ci]`.

### Task 2 : Licence, changelog, contribution, guide

**Files :** Create : `LICENSE`, `CHANGELOG.md`, `CONTRIBUTING.md`,
`.github/ISSUE_TEMPLATE/bug.yml`, `.github/ISSUE_TEMPLATE/idea.yml`,
`.github/ISSUE_TEMPLATE/config.yml`, `docs/GUIDE.md`.

- [ ] **Step 1 :** `LICENSE` : texte MIT exact, titulaire `Lenular91`.
- [ ] **Step 2 :** `CHANGELOG.md` (Keep a Changelog, anglais) : `[1.0.0] -
  2026-12-10`, sections Added par thème à partir de `docs/ROADMAP.md`
  (phases 1 à 33).
- [ ] **Step 3 :** `CONTRIBUTING.md` (anglais) : prérequis, `start.cmd`,
  commandes de vérification de `docs/DEVELOPMENT.md`, règles (Windows 11,
  CLUF jamais accepté automatiquement, pas de commande système venue du
  frontend). Modèles d'issues : bug (version, Windows, étapes, journal) et
  idée ; `config.yml` sans issue vide.
- [ ] **Step 4 :** `docs/GUIDE.md` : sections « Accès à distance » à
  « Donner les mods à ses amis » du README actuel, à jour (phase 33
  comprise).
- [ ] **Step 5 :** commit `docs(repo): license, changelog, contributing, guide [skip ci]`.

### Task 3 : Captures d'écran

**Files :** Create : `docs/images/dashboard.png`, `server.png`,
`create-server.png`, `identity.png` (+ une capture mobile si lisible).

- [ ] **Step 1 :** MineControl isolé (`MINECONTROL_DATA_DIR` dans le
  scratchpad, port libre), Java 25, serveur Vanilla 26.3 « Survie entre
  amis », CLUF accepté pour lui seul, icône et MOTD en couleurs, lancé.
- [ ] **Step 2 :** captures par un script Playwright hors dépôt
  (1440 × 900, échelle 1) : tableau de bord, page du serveur (console et
  graphiques), assistant de création, réglages d'identité.
- [ ] **Step 3 :** relire chaque image : aucun chemin personnel, aucune
  adresse, aucune donnée de l'utilisateur. Arrêt propre, tout supprimé.
- [ ] **Step 4 :** commit `docs(repo): screenshots [skip ci]`.

### Task 4 : README anglais et français

**Files :** Modify : `README.md` ; Create : `README.fr.md`.

- [ ] **Step 1 :** `README.md` : logo (`frontend/public` ou
  `docs/images`), accroche, badges (CI, licence, version, Windows 11),
  lien « Français », captures, fonctionnalités par thème, installation,
  premier serveur, jouer avec des amis, accès à distance, sécurité,
  développement, documentation, licence.
- [ ] **Step 2 :** `README.fr.md` : même contenu en français, lien
  « English », renvoi vers `docs/GUIDE.md`.
- [ ] **Step 3 :** vérification des liens : script hors dépôt qui extrait
  les liens relatifs des deux README et vérifie que chaque fichier existe —
  0 manquant. Relecture contre la ROADMAP (rien de refusé ni d'absent).
- [ ] **Step 4 :** commit `docs(repo): professional README in English and French [skip ci]`.

### Task 5 : Installateur 1.0.0

- [ ] **Step 1 :** `scripts\build-installer.cmd` — Expected :
  `dist\MineControl-Setup-1.0.0.exe`.
- [ ] **Step 2 :** essai : installation silencieuse dans un dossier de test
  (`/DIR=… /SILENT`), MineControl démarré avec un `MINECONTROL_DATA_DIR`
  isolé, `GET /api/v1/health` → version 1.0.0, arrêt, désinstallation
  silencieuse ; rien ne reste. SHA-256 calculé.
- [ ] **Step 3 :** pas de commit (`dist/` ignoré) ; résultat dans le ledger.

### Task 6 : Publication

- [ ] **Step 1 :** `winget install GitHub.cli` ; demander à l'utilisateur
  `gh auth login` (jamais fait à sa place) ; `gh auth status` OK.
- [ ] **Step 2 :** demander la fusion de `release/1.0.0` dans `main` ;
  après accord, fusion habituelle.
- [ ] **Step 3 :** préparer les notes (section 1.0.0 du CHANGELOG + SHA-256
  + avertissement SmartScreen), les montrer ; après accord :
  `git tag -a v1.0.0` sur le commit de fusion, `git push origin v1.0.0`,
  `gh release create v1.0.0 dist/MineControl-Setup-1.0.0.exe --title
  "MineControl 1.0.0" --notes-file <notes>`.
- [ ] **Step 4 :** `gh release view v1.0.0` : actif présent, taille et
  SHA-256 conformes. Description et sujets du dépôt proposés
  (`gh repo edit`) avec accord.
