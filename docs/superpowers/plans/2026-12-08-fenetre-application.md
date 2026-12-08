# Fenêtre d'application intégrée — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** MineControl installé s'ouvre dans sa propre fenêtre (pywebview / WebView2) ; fermer la fenêtre la cache, l'icône près de l'horloge la réaffiche.

**Architecture:** `minecontrol.tray` garde le backend en fil d'exécution (phase 22). La fenêtre pywebview occupe le fil principal, l'icône pystray passe en `run_detached`. Un second lancement réveille l'instance en marche par un événement Windows nommé.

**Tech Stack:** Python 3.12, pywebview 6.2 (WebView2, pythonnet), pystray, ctypes, Inno Setup.

**Spec:** `docs/superpowers/specs/2026-12-08-fenetre-application-design.md`

## Global Constraints

- Backend inchangé, toujours sur `127.0.0.1`, un seul worker ; interface inchangée.
- `start.cmd`, `dev.cmd`, Playwright : toujours le navigateur.
- Événement Windows : `Local\MineControl.Show` ; mutex inchangé `Local\MineControl.Tray`.
- Fichier d'état : `<data_dir>\window.json` ; taille par défaut 1280 × 800, minimale 960 × 600.
- Libellés du menu, dans l'ordre : « Ouvrir MineControl » (par défaut), « Ouvrir dans le navigateur », « Démarrer avec Windows », « Quitter ».
- Titre de la fenêtre : `MineControl`.
- pywebview : `ALLOW_DOWNLOADS = True`, `OPEN_EXTERNAL_LINKS_IN_BROWSER = True`, `debug=False`.
- Fermer la fenêtre = la cacher, jamais arrêter les serveurs ; « Quitter » = séquence d'arrêt existante, puis icône, puis fenêtre.
- Repli : fenêtre impossible → navigateur (comportement de la phase 22), message au journal.
- Nouvelle dépendance d'exécution : `pywebview` seulement (avec ses dépendances de `uv.lock`).
- Commits : `[skip ci]` et `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Second lancement** pendant que la fenêtre est cachée : elle réapparaît au premier plan, aucun second backend. → Tâche 1 `test_show_signal_wakes_the_running_instance`, Tâche 2 `test_main_signals_running_instance`.
2. **Écran débranché** (position retenue hors des écrans) : la fenêtre revient à une position par défaut visible. → Tâche 1 `test_offscreen_position_is_dropped`.
3. **`window.json` abîmé** ou d'une ancienne version : ignoré, taille par défaut. → Tâche 1 `test_corrupt_state_uses_defaults`.
4. **Croix de la fenêtre** pendant qu'un serveur tourne : rien ne s'arrête. → Tâche 2 `test_closing_hides_instead_of_quitting`.
5. **WebView2 absent** : MineControl s'ouvre dans le navigateur. → Tâche 2 `test_window_failure_falls_back_to_browser`.

---

### Task 1: État de la fenêtre et signal « réafficher »

**Files:**
- Create: `backend/src/minecontrol/desktop/window_state.py`
- Create: `backend/src/minecontrol/desktop/show_signal.py`
- Test: `backend/tests/unit/test_desktop_window_state.py`, `backend/tests/unit/test_desktop_show_signal.py`

**Interfaces — Produces:**
- `@dataclass(frozen=True) WindowState(width: int = 1280, height: int = 800, x: int | None = None, y: int | None = None, maximized: bool = False)`
- `load_window_state(path: Path, screens: Sequence[tuple[int, int, int, int]]) -> WindowState` : tailles bornées au minimum 960 × 600 ; `x`/`y` à `None` si le coin haut-gauche n'est dans aucun écran (`(left, top, width, height)`) ; fichier absent, illisible ou mal formé → `WindowState()`.
- `save_window_state(path: Path, state: WindowState) -> None` (écriture atomique, utf-8).
- `SHOW_EVENT_NAME = "Local\\MineControl.Show"`
- `class ShowSignal(name: str = SHOW_EVENT_NAME)` : `notify() -> bool` (ouvre l'événement existant et le signale ; False s'il n'existe pas), `listen(callback: Callable[[], None]) -> None` (crée l'événement auto-reset, fil démon qui appelle `callback` à chaque signal), `close() -> None` (arrête le fil, ferme le handle).

- [ ] **Step 1: Tests qui échouent**

```python
def test_state_round_trip(tmp_path): ...            # save puis load sur un écran (0,0,1920,1080) → égal
def test_corrupt_state_uses_defaults(tmp_path):     # "{pas du json", puis '{"width": "x"}' → WindowState()
def test_offscreen_position_is_dropped(tmp_path):   # x=3000 avec un écran (0,0,1920,1080) → x is None and y is None, taille gardée
def test_size_is_at_least_the_minimum(tmp_path):    # width=200,height=100 → (960, 600)
def test_show_signal_wakes_the_running_instance():  # nom unique ; listen(cb) ; notify() is True ; cb appelé en < 2 s ; close()
def test_notify_without_listener_returns_false():   # nom unique → notify() is False
```

- [ ] **Step 2:** `uv run pytest -q -p no:cacheprovider tests/unit/test_desktop_window_state.py tests/unit/test_desktop_show_signal.py` → FAIL
- [ ] **Step 3:** Implémenter (ctypes `CreateEventW`, `OpenEventW(EVENT_MODIFY_STATE)`, `SetEvent`, `WaitForSingleObject` avec délai de 500 ms pour pouvoir s'arrêter).
- [ ] **Step 4:** ruff, mypy, ces tests → PASS
- [ ] **Step 5: Commit** `feat(desktop): remember the window's place and wake the running instance [skip ci]`

### Task 2: Fenêtre pywebview dans le lanceur

**Files:**
- Modify: `backend/pyproject.toml`, `backend/uv.lock` (`pywebview>=6.2,<6.3`)
- Create: `backend/src/minecontrol/desktop/app_window.py`
- Modify: `backend/src/minecontrol/desktop/tray_icon.py`, `backend/src/minecontrol/tray.py`
- Test: `backend/tests/unit/test_desktop_app_window.py`, `backend/tests/unit/test_desktop_tray.py`

**Interfaces:**
- Consumes : Tâche 1 ; `BackgroundServer`, `TrayIcon`, `SingleInstance`, `DataLayout`.
- Produces :
  - `class AppWindow(url: str, state_path: Path, webview_module: Any = None)` (module injectable pour les tests) : `start(hidden: bool) -> None` (bloquant, fil principal ; crée la fenêtre, branche `closing` → cache et annule, enregistre l'état à chaque masquage), `show() -> None` (restaure et met au premier plan, sûr depuis un autre fil), `destroy() -> None` (enregistre l'état puis détruit ; fait revenir `start`).
  - `class WindowUnavailable(Exception)` levée par `start` si pywebview ne peut pas créer la fenêtre.
  - `TrayIcon` : nouveau paramètre `window: AppWindow | None` ; « Ouvrir MineControl » → `window.show()` (ou navigateur si `None`) ; nouvel élément « Ouvrir dans le navigateur » ; `quit()` → `server.stop()`, `icon.stop()`, puis `window.destroy()` ; `run_detached() -> None`.
  - `tray.main` : instance déjà là → `ShowSignal().notify()`, sinon navigateur ; démarre le backend ; `ShowSignal.listen(window.show)` ; `icon.run_detached()` ; `window.start(hidden=args.no_browser)` ; sur `WindowUnavailable` → navigateur (sauf `--no-browser`) et `icon.run()` comme en phase 22 ; en sortie : `server.stop()`, signal fermé, mutex libéré.

- [ ] **Step 1: Tests qui échouent** (faux module webview qui enregistre les appels)

```python
def test_window_settings_allow_downloads_and_external_links(): ...  # settings["ALLOW_DOWNLOADS"] is True, ["OPEN_EXTERNAL_LINKS_IN_BROWSER"] is True, start(debug=False)
def test_window_uses_saved_state(tmp_path): ...                      # width/height/x/y passés à create_window
def test_closing_hides_instead_of_quitting(tmp_path): ...            # handler closing retourne False, window.hide appelé, window.json écrit
def test_menu_labels_and_default(): ...                              # 4 libellés exacts, dans l'ordre
def test_open_shows_the_window(): ...                                # window.show appelé, aucun navigateur
def test_open_in_browser(): ...                                      # opened == [server.url]
def test_quit_stops_server_then_icon_then_window(): ...              # ordre exact des événements
def test_main_signals_running_instance(monkeypatch): ...             # acquire False, notify True → navigateur non ouvert, retour 0
def test_window_failure_falls_back_to_browser(monkeypatch): ...      # start lève WindowUnavailable → navigateur ouvert, TrayIcon.run appelé
```

- [ ] **Step 2:** lancer, vérifier l'échec.
- [ ] **Step 3:** `uv add "pywebview>=6.2,<6.3"`, override mypy si pas de types ; implémenter.
- [ ] **Step 4:** ruff, mypy, toute la suite → PASS. Essai : `MINECONTROL_DATA_DIR=<temp> MINECONTROL_PORT=8123 uv run pythonw -m minecontrol.tray` → fenêtre ouverte sur l'interface ; la croix la cache ; un second lancement la réaffiche.
- [ ] **Step 5: Commit** `feat(desktop): MineControl in its own window, hidden on close, shown again from the tray [skip ci]`

### Task 3: `app.cmd`, installateur, essai réel et documentation

**Files:**
- Create: `scripts/app.cmd` (construit l'interface comme `start.cmd`, puis `uv run --frozen pythonw -m minecontrol.tray` avec `MINECONTROL_FRONTEND_DIR` vers `frontend\dist`)
- Create: `docs/adr/0030-fenetre-application.md`
- Modify: `docs/adr/README.md`, `docs/adr/0029-installation-windows.md` (« Précisée par »), `docs/ROADMAP.md` (phase 23), `README.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT.md` (`app.cmd`)

- [ ] **Step 1:** `scripts\build-installer.cmd` ; vérifier que `pythonnet`, `clr_loader` et `webview` sont dans `installer\build\MineControl\python\Lib\site-packages`.
- [ ] **Step 2: Essai réel** dans un dossier temporaire (`/CURRENTUSER`, `MINECONTROL_DATA_DIR`, port 8123) : la fenêtre s'ouvre avec Python embarquable ; `/api/v1/health` répond ; un second lancement ne démarre pas de second backend ; désinstallation silencieuse propre.
- [ ] **Step 3:** ADR 0030 (approches, pywebview, fil principal, signal, état, repli, essai réel) et documents.
- [ ] **Step 4: Commit** `docs(app-window): ADR 0030, app.cmd, roadmap and README for the application window [skip ci]`
