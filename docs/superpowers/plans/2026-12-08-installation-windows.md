# Installation Windows de MineControl — plan de mise en œuvre

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fabriquer `MineControl-Setup-<version>.exe`, qui installe MineControl
sur un PC Windows sans outils de développeur. MineControl y tourne en
arrière-plan, avec une icône près de l'horloge.

**Architecture:**
- Un paquet `minecontrol.desktop` (instance unique, démarrage avec Windows,
  serveur uvicorn dans un fil d'exécution, icône `pystray`) et un point
  d'entrée `python -m minecontrol.tray`.
- Un script de fabrication (`installer/build_installer.py`) assemble le
  Python embarquable officiel vérifié, les dépendances exactes de `uv.lock`
  et l'interface construite.
- Inno Setup (`installer/MineControl.iss`) en fait l'installateur.

**Tech Stack:** Python 3.12, uvicorn, pystray et Pillow, ctypes et winreg,
Inno Setup 6, uv, Vite.

**Spec:** `docs/superpowers/specs/2026-12-08-installation-windows-design.md`

## Global Constraints

- **Écoute** : backend sur `127.0.0.1` seulement ; une seule instance de
  uvicorn (`workers=1`).
- **Données** : toujours dans `%LOCALAPPDATA%\MineControl`. Jamais touchées
  à l'installation ni à la mise à jour ; à la désinstallation, seulement si
  la case (décochée par défaut) est cochée.
- **Arrêt** : « Quitter » et la mise à jour arrêtent proprement les serveurs
  Minecraft, par la séquence d'arrêt existante de `main.lifespan`. Jamais
  d'arrêt forcé du processus.
- **EULA** : jamais acceptée automatiquement.
- **Démarrer avec Windows** : désactivé par défaut. Valeur `MineControl` dans
  `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.
- **Commande de démarrage** :
  `"<install>\python\pythonw.exe" -m minecontrol.tray --no-browser`.
- **Mutex** : `Local\MineControl.Tray`, partagé par le lanceur et `AppMutex`
  d'Inno Setup.
- **Version** : une seule source, `backend/pyproject.toml`. Installateur
  `dist/MineControl-Setup-<version>.exe`.
- **Python embarquable** : python.org, version et SHA-256 fixés dans le
  script de fabrication, vérifiés avant usage.
- **Dépendances** : exactes de `uv.lock`, vérifiées par empreinte. Les
  dépendances de développement ne sont jamais embarquées.
- **Nouvelle dépendance d'exécution** : `pystray` (et `Pillow`). Aucune
  autre.
- **Fabrication** : locale. Chaque commit finit par `[skip ci]` et porte la
  ligne `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Langue** : textes visibles (menu, messages, installateur) en français ;
  code et commentaires en anglais.
- **Développement inchangé** : `start.cmd` et `dev.cmd` restent comme
  aujourd'hui.

## Review Focus

1. **Port 8000 déjà pris** (par `start.cmd` de développement ou un autre
   programme) : boîte de message française qui le dit, puis arrêt du
   lanceur. Pas d'icône fantôme. → Tâche 2 :
   `test_port_taken_raises_launch_error`.
2. **« Quitter » pendant qu'un serveur Minecraft tourne** : la séquence
   d'arrêt de l'application s'exécute entièrement (`processes.shutdown`
   appelé) avant la fin du processus. → Tâche 2 :
   `test_stop_runs_application_shutdown`.
3. **Deuxième lancement** (raccourci recliqué, démarrage avec Windows alors
   que c'est déjà ouvert) : ouvre seulement l'interface, ne démarre pas un
   second backend. → Tâche 1 : `test_second_instance_is_detected` ; Tâche 3 :
   `test_main_opens_browser_when_already_running`.
4. **Dossier d'installation avec espaces** (`C:\Program Files\MineControl`) :
   la commande de « Démarrer avec Windows » est entre guillemets et
   fonctionne. → Tâche 1 : `test_startup_command_quotes_path_with_spaces`.
5. **Nom d'utilisateur avec accents ou espaces** dans `%LOCALAPPDATA%` : le
   lanceur et ses journaux fonctionnent. → Tâche 2 :
   `test_logs_go_to_data_dir_with_unicode_path`.

---

### Task 1: Instance unique et démarrage avec Windows

**Files:**
- Create: `backend/src/minecontrol/desktop/__init__.py` (docstring seulement)
- Create: `backend/src/minecontrol/desktop/instance.py`
- Create: `backend/src/minecontrol/desktop/startup.py`
- Test: `backend/tests/unit/test_desktop_instance.py`,
  `backend/tests/unit/test_desktop_startup.py`

**Interfaces:**
- Produces :
  - `instance.MUTEX_NAME = "Local\\MineControl.Tray"`
  - `class SingleInstance` : `__init__(name: str = MUTEX_NAME)`,
    `acquire() -> bool` (False si une autre instance le tient), `release()
    -> None`, et utilisable comme gestionnaire de contexte. Implémenté par
    `ctypes.windll.kernel32.CreateMutexW` + `GetLastError() ==
    ERROR_ALREADY_EXISTS (183)`.
  - `startup.RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"`,
    `startup.VALUE_NAME = "MineControl"`
  - `startup.startup_command(pythonw: Path) -> str` →
    `"<pythonw>" -m minecontrol.tray --no-browser`
  - `class StartupEntry` : `__init__(key_path: str = RUN_KEY, value_name: str
    = VALUE_NAME)`, `is_enabled() -> bool`, `enable(command: str) -> None`,
    `disable() -> None` (sans erreur si absente). Implémenté par `winreg`,
    sous `HKEY_CURRENT_USER`.

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_second_instance_is_detected() -> None:
    name = f"Local\\MineControl.Test.{uuid.uuid4().hex}"
    with SingleInstance(name) as first:
        assert first.acquired
        second = SingleInstance(name)
        assert second.acquire() is False
        second.release()
    third = SingleInstance(name)
    assert third.acquire() is True
    third.release()

def test_startup_command_quotes_path_with_spaces() -> None:
    command = startup_command(Path(r"C:\Program Files\MineControl\python\pythonw.exe"))
    assert command == r'"C:\Program Files\MineControl\python\pythonw.exe" -m minecontrol.tray --no-browser'

def test_startup_entry_round_trip() -> None:
    # a throwaway key, never the real Run key
    entry = StartupEntry(rf"Software\MineControlTests\{uuid.uuid4().hex}", "MineControl")
    try:
        assert entry.is_enabled() is False
        entry.enable("cmd")
        assert entry.is_enabled() is True
        entry.disable()
        entry.disable()  # twice: no error
        assert entry.is_enabled() is False
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, entry.key_path)
```

- [ ] **Step 2: Lancer les tests, vérifier qu'ils échouent**

Run: `uv run pytest -q -p no:cacheprovider tests/unit/test_desktop_instance.py tests/unit/test_desktop_startup.py`
Expected: FAIL (`ModuleNotFoundError: minecontrol.desktop`)

- [ ] **Step 3: Implémenter `instance.py` et `startup.py` selon Interfaces**

`SingleInstance.acquired: bool` (exposé pour le contexte). `release` ferme le
handle (`CloseHandle`). `StartupEntry.key_path` est public (le test le lit).

- [ ] **Step 4: Lancer les tests et les vérifications**

Run: `uv run ruff check . && uv run mypy src tests && uv run pytest -q -p no:cacheprovider tests/unit/test_desktop_instance.py tests/unit/test_desktop_startup.py`
Expected: tout passe

- [ ] **Step 5: Commit**

```bash
git add backend/src/minecontrol/desktop backend/tests/unit/test_desktop_instance.py backend/tests/unit/test_desktop_startup.py
git commit -m "feat(desktop): single instance and start with Windows [skip ci]"
```

### Task 2: Serveur dans un fil d'exécution, arrêt propre, journaux

**Files:**
- Create: `backend/src/minecontrol/desktop/server.py`
- Modify: `backend/src/minecontrol/__main__.py` (extraire la construction
  des options pour la partager ; comportement de `minecontrol` inchangé)
- Test: `backend/tests/unit/test_desktop_server.py`

**Interfaces:**
- Consumes : `__main__.uvicorn_options(args, settings)`, `HOST`,
  `APP_FACTORY`, `Settings`
- Produces :
  - `class LaunchError(Exception)` : `message: str`, en français, prêt à
    afficher.
  - `class BackgroundServer` : `__init__(settings: Settings)`, `start(timeout:
    float = 60.0) -> None` (lève `LaunchError` si le port est pris ou si
    `/api/v1/health` ne répond pas à temps), `url: str`
    (`http://127.0.0.1:<port>/`), `stop(timeout: float = 600.0) -> None`
    (met `server.should_exit = True`, puis attend la fin du fil : la phase
    d'arrêt de `lifespan` s'exécute), `running: bool`.
  - `port_is_free(port: int) -> bool` : tentative de `bind` sur
    `127.0.0.1`.
  - `configure_logging(logs_dir: Path) -> Path` : journal tournant
    `logs_dir / "minecontrol.log"` (`RotatingFileHandler`, 5 Mio × 3,
    `encoding="utf-8"`) ; retourne le chemin.

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_server_starts_answers_and_stops(tmp_path: Path, monkeypatch) -> None:
    settings = _settings(tmp_path, _free_port())  # MINECONTROL_DATA_DIR=tmp_path
    server = BackgroundServer(settings)
    server.start()
    assert httpx2.get(f"{server.url}api/v1/health").status_code == 200
    server.stop()
    assert server.running is False

def test_stop_runs_application_shutdown(tmp_path: Path, monkeypatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(ProcessManager, "shutdown", lambda self: calls.append("processes"))
    server = BackgroundServer(_settings(tmp_path, _free_port()))
    server.start()
    server.stop()
    assert calls == ["processes"]

def test_port_taken_raises_launch_error(tmp_path: Path) -> None:
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0)); busy.listen()
        port = busy.getsockname()[1]
        with pytest.raises(LaunchError, match=f"port {port}"):
            BackgroundServer(_settings(tmp_path, port)).start()

def test_logs_go_to_data_dir_with_unicode_path(tmp_path: Path) -> None:
    logs = tmp_path / "Clément Dupont" / "logs"
    path = configure_logging(logs)
    logging.getLogger("minecontrol").warning("é")
    assert path == logs / "minecontrol.log"
    assert "é" in path.read_text(encoding="utf-8")
```

Message attendu de `LaunchError` pour le port :
`Le port {port} est déjà utilisé par un autre programme (peut-être MineControl lancé depuis start.cmd). Fermez-le, puis relancez MineControl.`

- [ ] **Step 2: Lancer les tests, vérifier qu'ils échouent**

Run: `uv run pytest -q -p no:cacheprovider tests/unit/test_desktop_server.py`
Expected: FAIL (module absent)

- [ ] **Step 3: Implémenter `server.py`**

`uvicorn.Server(uvicorn.Config(**options))` lancé par `server.run()` dans un
`threading.Thread`. Les gestionnaires de signaux ne s'installent pas hors du
fil principal : surcharger `install_signal_handlers` par une fonction vide.
Vérifier le port avec `port_is_free` avant de démarrer. Attendre la santé
par sondage `httpx2` (pas de 0,2 s). Mettre `os.environ["MINECONTROL_PORT"]`
comme `__main__.main`.

- [ ] **Step 4: Lancer les tests et les vérifications**

Run: `uv run ruff check . && uv run mypy src tests && uv run pytest -q -p no:cacheprovider tests/unit/test_desktop_server.py tests/unit/test_main.py`
Expected: tout passe (`test_main.py` = tests existants de `__main__`, s'il
porte un autre nom, celui qui couvre `uvicorn_options`)

- [ ] **Step 5: Commit**

```bash
git add backend/src/minecontrol/desktop/server.py backend/src/minecontrol/__main__.py backend/tests/unit/test_desktop_server.py
git commit -m "feat(desktop): run the backend in a thread, stop it cleanly, log to the data folder [skip ci]"
```

### Task 3: Icône près de l'horloge et point d'entrée `minecontrol.tray`

**Files:**
- Modify: `backend/pyproject.toml` (dépendances `pystray`, `Pillow` ;
  `uv lock`)
- Create: `backend/src/minecontrol/desktop/tray_icon.py`
- Create: `backend/src/minecontrol/desktop/dialogs.py` (`show_error(title: str,
  message: str) -> None` via `ctypes.windll.user32.MessageBoxW`, icône
  erreur)
- Create: `backend/src/minecontrol/tray.py` (`main(argv: Sequence[str] |
  None = None) -> int`, et `if __name__ == "__main__": raise
  SystemExit(main())`)
- Create: `backend/src/minecontrol/desktop/MineControl.png` (le cube violet
  du logo en 64×64, commité, aussi source de l'`.ico` en tâche 4)
- Test: `backend/tests/unit/test_desktop_tray.py`

**Interfaces:**
- Consumes : `SingleInstance`, `StartupEntry`, `startup_command`,
  `BackgroundServer`, `LaunchError`, `configure_logging`, `Settings`,
  `DataLayout`.
- Produces :
  - `tray.main(argv)` : option `--no-browser`. Suite d'actions :
    1. si `SingleInstance.acquire()` est faux → `webbrowser.open(url)`,
       retourne 0 ;
    2. sinon `configure_logging`, `BackgroundServer.start()` (`LaunchError`
       → `show_error("MineControl", message)`, retourne 1) ;
    3. ouvre le navigateur sauf avec `--no-browser` ;
    4. `TrayIcon.run()` (bloquant) ;
    5. en sortie, `server.stop()`, `release()`, retourne 0.
  - `class TrayIcon` : `__init__(server: BackgroundServer, startup:
    StartupEntry, pythonw: Path, open_url: Callable[[str], object] =
    webbrowser.open)`, `run() -> None`, `menu_items() -> list[tuple[str,
    Callable]]` (testable sans afficher l'icône). Libellés exacts :
    « Ouvrir MineControl » (par défaut), « Démarrer avec Windows » (case),
    « Quitter ». Infobulle « MineControl », puis « MineControl — arrêt en
    cours… » pendant `stop()`.
  - `pythonw` : `Path(sys.executable).with_name("pythonw.exe")`.

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_menu_labels_and_default() -> None:
    icon = TrayIcon(FakeServer(), FakeStartup(), Path("p/pythonw.exe"), open_url=opened.append)
    assert [label for label, _ in icon.menu_items()] == ["Ouvrir MineControl", "Démarrer avec Windows", "Quitter"]

def test_open_opens_the_interface() -> None: ...       # opened == ["http://127.0.0.1:8123/"]
def test_toggle_start_with_windows() -> None: ...      # enable(startup_command(pythonw)) puis disable()
def test_quit_stops_the_server_then_the_icon() -> None: ...  # ordre : server.stop puis icon.stop

def test_main_opens_browser_when_already_running(monkeypatch) -> None:
    monkeypatch.setattr(SingleInstance, "acquire", lambda self: False)
    started = []
    monkeypatch.setattr(BackgroundServer, "start", lambda self, timeout=60.0: started.append(1))
    assert tray.main([]) == 0
    assert started == [] and opened == ["http://127.0.0.1:8000/"]

def test_main_shows_launch_errors(monkeypatch) -> None: ...  # show_error appelé avec le message, retour 1
```

- [ ] **Step 2: Lancer les tests, vérifier qu'ils échouent**

Run: `uv run pytest -q -p no:cacheprovider tests/unit/test_desktop_tray.py`
Expected: FAIL

- [ ] **Step 3: Ajouter `pystray` et `Pillow`, implémenter `tray_icon.py`,
  `dialogs.py`, `tray.py`**

`uv add "pystray>=0.19.5,<0.20" "Pillow>=12,<13"` (ou les versions courantes,
bornées comme les autres). Image de l'icône chargée depuis
`MineControl.png` par `importlib.resources`. `pystray.MenuItem("Démarrer
avec Windows", ..., checked=lambda item: startup.is_enabled())`.

- [ ] **Step 4: Vérifications, puis essai manuel**

Run: `uv run ruff check . && uv run mypy src tests && uv run pytest -q -p no:cacheprovider`
Expected: tout passe.

Essai : `MINECONTROL_DATA_DIR=<temp> MINECONTROL_PORT=8123 uv run pythonw -m minecontrol.tray`
→ l'icône apparaît, l'interface s'ouvre, « Quitter » ferme tout ; un second
lancement ouvre seulement le navigateur.

- [ ] **Step 5: Commit**

```bash
git add backend/pyproject.toml backend/uv.lock backend/src/minecontrol/desktop backend/src/minecontrol/tray.py backend/tests/unit/test_desktop_tray.py
git commit -m "feat(desktop): tray icon to open, start with Windows and quit MineControl [skip ci]"
```

### Task 4: Script de fabrication du dossier d'application

**Files:**
- Create: `installer/build_installer.py`
- Create: `scripts/build-installer.cmd` (`uv run --project backend python
  installer\build_installer.py %*`)
- Modify: `.gitignore` (`/installer/cache/`, `/installer/build/` ; `dist/`
  est déjà ignoré)
- Test: `backend/tests/unit/test_build_installer.py` (charge le script par
  `importlib.util.spec_from_file_location`)

**Interfaces:**
- Produces (dans `build_installer.py`) :
  - `PYTHON_VERSION = "3.12.<x>"`, `PYTHON_EMBED_SHA256 = "<sha256 relevé sur
    python.org>"`, `PYTHON_EMBED_URL =
    f"https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip"`
  - `class BuildError(Exception)`
  - `verify_sha256(path: Path, expected: str) -> None` (lève `BuildError`)
  - `enable_site_packages(pth: Path) -> None` : décommente `import site` et
    ajoute `Lib\site-packages` si absent ; idempotent.
  - `runtime_requirements(backend: Path) -> str` : sortie de `uv export
    --frozen --no-dev --no-emit-project --format requirements-txt`.
  - `project_version(backend: Path) -> str` (lit `pyproject.toml` par
    `tomllib`).
  - `build_app_folder(repo: Path, out: Path) -> Path` : interface (`npm ci`,
    `npm run build:app`), Python vérifié, dépendances (`uv pip install
    --target <out>/python/Lib/site-packages --python-platform
    x86_64-pc-windows-msvc --python-version 3.12 --require-hashes -r
    <requirements>`), `uv build --wheel` puis installation du paquet sans
    dépendances, copie de `frontend/dist` vers `<out>/frontend`, `.ico`
    depuis `MineControl.png` (Pillow). Retourne `<out>`.
  - `main(argv) -> int` : options `--skip-installer` (s'arrête après le
    dossier). Messages de progression en français.

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_bad_checksum_stops_the_build(tmp_path): ...       # BuildError, fichier non utilisé
def test_site_packages_enabled_once(tmp_path):
    pth = tmp_path / "python312._pth"
    pth.write_text("python312.zip\n.\n#import site\n", encoding="ascii")
    build.enable_site_packages(pth); build.enable_site_packages(pth)
    assert pth.read_text(encoding="ascii").splitlines() == ["python312.zip", ".", "Lib\\site-packages", "import site"]
def test_runtime_requirements_have_no_dev_tools():
    text = build.runtime_requirements(BACKEND)
    assert "fastapi==" in text and "pystray==" in text and "--hash=sha256:" in text
    assert "pytest" not in text and "ruff" not in text and "mypy" not in text
def test_project_version():
    assert build.project_version(BACKEND) == "0.1.0"
```

- [ ] **Step 2: Lancer les tests, vérifier qu'ils échouent**

Run: `uv run pytest -q -p no:cacheprovider tests/unit/test_build_installer.py`
Expected: FAIL

- [ ] **Step 3: Implémenter `build_installer.py` et `build-installer.cmd`**

Relever la dernière 3.12.x qui a un `embed-amd64.zip` sur python.org et son
SHA-256 (page de la version), les fixer en constantes. Téléchargement en
cache dans `installer/cache/`. Commandes lancées par `subprocess.run([...],
check=True)` en liste, jamais de shell.

- [ ] **Step 4: Vérifications, puis fabrication du dossier**

Run: `uv run ruff check . ../installer && uv run mypy src tests ../installer && uv run pytest -q -p no:cacheprovider`
puis `scripts\build-installer.cmd --skip-installer`
Expected: tout passe ; dans `installer/build/MineControl/`,
`python\pythonw.exe -m minecontrol.tray` (avec `MINECONTROL_DATA_DIR`
temporaire, `MINECONTROL_PORT=8123`, `MINECONTROL_FRONTEND_DIR` vers
`frontend`) démarre l'icône et sert l'interface.

- [ ] **Step 5: Commit**

```bash
git add installer/build_installer.py scripts/build-installer.cmd .gitignore backend/tests/unit/test_build_installer.py
git commit -m "build(installer): assemble the app folder from verified Python and locked dependencies [skip ci]"
```

### Task 5: Installateur Inno Setup et essai réel

**Files:**
- Create: `installer/MineControl.iss`
- Modify: `installer/build_installer.py` (étape Inno Setup : trouver
  `ISCC.exe`, lancer avec `/DAppVersion=<version>`)
- Modify: `backend/src/minecontrol/tray.py` (si le dossier `frontend` est à
  côté de `python`, définir `MINECONTROL_FRONTEND_DIR` avant `Settings()`)
- Test: `backend/tests/unit/test_desktop_tray.py` (cas du dossier
  `frontend` voisin), `backend/tests/unit/test_build_installer.py` (ISCC
  absent → `BuildError` avec `winget install JRSoftware.InnoSetup`)

**Interfaces:**
- Consumes : dossier `installer/build/MineControl/` (tâche 4), `MUTEX_NAME`,
  `RUN_KEY`, `VALUE_NAME`.
- Produces : `dist/MineControl-Setup-<version>.exe`

Contenu fixé de `MineControl.iss` :
- `AppId` fixe (un GUID entre accolades) ;
- `AppName=MineControl`, `AppVersion={#AppVersion}` ;
- `DefaultDirName={autopf}\MineControl`, `PrivilegesRequired=admin` ;
- `AppMutex=Local\MineControl.Tray`, `CloseApplications=no` ;
- `Languages` : `compiler:Languages\French.isl` ;
- `SetupIconFile` : l'`.ico` ;
- `OutputBaseFilename=MineControl-Setup-{#AppVersion}`.

Raccourcis et fin d'installation :
- `[Icons]` : menu Démarrer, et bureau en tâche optionnelle, qui lancent
  `{app}\python\pythonw.exe` avec les paramètres `-m minecontrol.tray` et
  l'icône ;
- `[Run]` : case « Lancer MineControl » (`postinstall nowait`).

Désinstallation :
- `[UninstallDelete]` : seulement `{app}` ;
- `[Registry]` : la valeur Run est supprimée à la désinstallation
  (`uninsdeletevalue`) ;
- `[Code]` : une page de désinstallation avec la case décochée « Effacer
  aussi mes serveurs, mondes et sauvegardes (%LOCALAPPDATA%\MineControl) »
  et un avertissement. Si elle est cochée, `DelTree` de ce dossier.

- [ ] **Step 1: Écrire les tests qui échouent** (les deux ci-dessus)
- [ ] **Step 2: Les lancer, vérifier qu'ils échouent**
- [ ] **Step 3: Écrire `MineControl.iss` et l'étape Inno Setup**
- [ ] **Step 4: Vérifications et essai réel**

Run : vérifications habituelles, puis `scripts\build-installer.cmd`.

Puis :
1. installation silencieuse `dist\MineControl-Setup-0.1.0.exe /VERYSILENT
   /DIR=<temp>\app` ;
2. lancement avec `MINECONTROL_DATA_DIR=<temp>\data` et
   `MINECONTROL_PORT=8123` ;
3. `/api/v1/health` répond 200, l'interface est servie ;
4. une relance n'ouvre que le navigateur ;
5. « Quitter » ;
6. désinstallation silencieuse (`unins000.exe /VERYSILENT`) : `<temp>\app`
   n'existe plus et `<temp>\data` est intact.

Jamais dans `Program Files` ni dans les vraies données sans accord de
l'utilisateur.

- [ ] **Step 5: Commit**

```bash
git add installer/MineControl.iss installer/build_installer.py backend/src/minecontrol/tray.py backend/tests/unit/test_desktop_tray.py backend/tests/unit/test_build_installer.py
git commit -m "build(installer): Inno Setup installer, French, with clean update and uninstall [skip ci]"
```

### Task 6: Documentation et ADR 0029

**Files:**
- Create: `docs/adr/0029-installation-windows.md`
- Modify:
  - `docs/adr/README.md` (ligne 0029) ;
  - `docs/ROADMAP.md` (phase 22 et ses étapes ; « Plus tard : accès à
    distance par réseau privé, Forge avant 1.13 ») ;
  - `README.md` (sections « Installer MineControl », avec l'avertissement
    SmartScreen, et « Fabriquer l'installateur ») ;
  - `docs/ARCHITECTURE.md` (paquet `desktop`, `minecontrol.tray`,
    `installer/`, dépendance `pystray`).

- [ ] **Step 1: Écrire l'ADR 0029 et mettre à jour les documents**

Contenu de l'ADR : les approches A, B et C, et pourquoi A ; la justification
de `pystray` ; le mutex partagé avec Inno Setup ; « Démarrer avec Windows »
par HKCU ; les données jamais touchées ; pas de signature ; l'essai réel.

- [ ] **Step 2: Vérifier les liens et la cohérence** (les chemins cités
  existent)
- [ ] **Step 3: Commit**

```bash
git add docs/adr/0029-installation-windows.md docs/adr/README.md docs/ROADMAP.md README.md docs/ARCHITECTURE.md
git commit -m "docs(installer): ADR 0029, roadmap, README and architecture for the Windows installer [skip ci]"
```
