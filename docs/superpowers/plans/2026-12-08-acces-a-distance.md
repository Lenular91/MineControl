# Accès à distance — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** MineControl utilisable depuis un autre appareil du réseau Tailscale de l'utilisateur, avec un mot de passe, sans jamais quitter `127.0.0.1`.

**Architecture:** Tailscale Serve transmet `https://<machine>.<tailnet>.ts.net` à `http://127.0.0.1:<port>`. Le `Host` distingue local et distant ; un middleware exige une session pour le distant. Une page guidée pilote Tailscale par des commandes fixes.

**Tech Stack:** FastAPI, SQLAlchemy et Alembic, `hashlib.scrypt`, `secrets`, `subprocess` (liste, sans shell), React avec TanStack Query.

**Spec:** `docs/superpowers/specs/2026-12-08-acces-a-distance-design.md`

## Global Constraints

- **Écoute :** backend toujours lié à `127.0.0.1`. Jamais de Funnel, jamais de `0.0.0.0`.
- **Activation :** accès à distance désactivé par défaut ; activation impossible sans mot de passe.
- **Mot de passe :**
  - au moins 10 caractères ;
  - stockage `scrypt` (n=2**14, r=8, p=1, sel de 16 octets) ;
  - comparaison en temps constant (`hmac.compare_digest`).
- **Session :**
  - jeton `secrets.token_urlsafe(32)`, stocké haché en SHA-256 ;
  - cookie `minecontrol_session`, `HttpOnly`, `Secure`, `SameSite=Strict`, `Path=/` ;
  - durée 30 jours avec « rester connecté », sinon cookie de session (8 h côté serveur).
- **Essais ratés :** 5 essais ratés, puis attente de 60 s qui double à chaque nouvel échec, plafonnée à 3600 s. La réussite remet le compteur à zéro. Chaque échec écrit un événement `remote_login_failed` (WARNING).
- **Fermeture des sessions :** changer le mot de passe ou couper l'accès supprime toutes les sessions.
- **Réglages locaux seulement :** mot de passe, activation et désactivation se font depuis le PC. Depuis l'accès à distance, ils renvoient 403 `remote_local_only`.
- **Commandes `tailscale` :** fixes, en liste, délai de 20 s. Seul paramètre : le port, un entier.
- **Langue :** textes visibles en français ; code et commentaires en anglais.
- **Commits :** se terminent par `[skip ci]` et la ligne `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Tailscale Serve toujours actif après « Couper »** (par exemple si la commande `off` a échoué) : les requêtes avec le nom Tailscale reçoivent 400. → Tâche 3 `test_remote_host_refused_when_disabled`.
2. **Cookie volé ou ancien** après un changement de mot de passe : refusé (401). → Tâche 1 `test_password_change_ends_sessions`.
3. **Console WebSocket à distance sans session** : fermée avant l'acceptation. → Tâche 3 `test_remote_websocket_requires_session`.
4. **Essais ratés en rafale** : refusés pendant l'attente même avec le bon mot de passe ; 429 avec le délai. → Tâche 1 `test_lockout_blocks_even_the_right_password`.
5. **`tailscale serve` qui attend une autorisation HTTPS** et ne rend pas la main : le délai coupe la commande et le lien d'autorisation est rendu. → Tâche 2 `test_https_not_enabled_returns_consent_link`.

---

### Task 1: Données, mot de passe, sessions, essais limités

**Files:**
- Create: `backend/src/minecontrol/db/migrations/versions/20261208_0013_remote_access.py`
- Modify: `backend/src/minecontrol/db/models.py`
  - `RemoteAccess` : une seule ligne (`id=1`), avec `password_hash: str | None`, `enabled: bool`, `host: str | None`, `failed_attempts: int`, `locked_until: datetime | None`.
  - `RemoteSession` : `token_hash` (pk), `created_at`, `expires_at`.
- Create: `backend/src/minecontrol/services/remote_auth.py`
- Test: `backend/tests/unit/test_remote_auth.py`, `backend/tests/unit/test_migrations.py` (cas 0013, s'il existe un test par révision)

**Interfaces — Produces** (`services/remote_auth.py`) :
- `MIN_PASSWORD_LENGTH = 10`
- `class RemoteAuth(session: Session, now: Callable[[], datetime] = utcnow)` avec :
  - `settings() -> RemoteAccess` : crée la ligne au besoin ;
  - `set_password(password: str) -> None` : `RuleViolationError("remote_password_too_short")` si trop court ; supprime les sessions ;
  - `check_password(password: str) -> bool` : `RemoteLockedError(retry_after: int)` pendant l'attente ; compte les échecs et écrit l'événement ;
  - `open_session(remember: bool) -> tuple[str, datetime | None]` : jeton en clair, et expiration du cookie (`None` = cookie de session) ;
  - `session_valid(token: str | None) -> bool` : supprime les sessions expirées ;
  - `close_session(token: str) -> None`, `close_all() -> None` ;
  - `enable(host: str) -> None` : `RuleViolationError("remote_password_required")` sans mot de passe ;
  - `disable() -> None` : `enabled=False` et `close_all()`.

- [ ] **Step 1: Tests qui échouent**

```python
def test_password_is_hashed_and_checked(session): ...          # hash commence par "scrypt$", bon → True, mauvais → False
def test_short_password_is_refused(session): ...               # "123456789" → RuleViolationError code remote_password_too_short
def test_password_change_ends_sessions(session): ...           # open_session puis set_password → session_valid(token) is False
def test_lockout_blocks_even_the_right_password(session): ...  # 5 échecs → 6e essai (bon) lève RemoteLockedError(retry_after=60) ; 6e échec après attente → 120
def test_lockout_is_capped_and_reset(session): ...             # plafond 3600 ; réussite → failed_attempts == 0
def test_failed_attempt_is_logged(session): ...                # événement kind "remote_login_failed", niveau WARNING
def test_session_expiry(session): ...                          # remember=False → expire à 8 h ; True → 30 j ; après expiration → False
def test_enable_requires_a_password(session): ...              # RuleViolationError remote_password_required
def test_disable_ends_sessions(session): ...
```

- [ ] **Step 2:** lancer les tests et vérifier qu'ils échouent.
- [ ] **Step 3:** écrire la migration `0013`, les modèles et le service.
- [ ] **Step 4:** ruff, mypy et pytest sur ces fichiers et sur les migrations → PASS.
- [ ] **Step 5: Commit** `feat(remote): password, sessions and throttled attempts for remote access [skip ci]`

### Task 2: Pilotage de Tailscale

**Files:**
- Create: `backend/src/minecontrol/services/tailscale.py`
- Test: `backend/tests/unit/test_tailscale.py`

**Interfaces — Produces:**
- `class TailscaleState(StrEnum)` : `NOT_INSTALLED`, `LOGGED_OUT`, `STOPPED`, `RUNNING`.
- `@dataclass TailscaleStatus(state: TailscaleState, dns_name: str | None, serving: bool)` : `dns_name` sans le point final.
- `class TailscaleError(Exception)` avec `code: str` (`tailscale_failed`, `tailscale_https_disabled`, `tailscale_timeout`) et `consent_url: str | None`.
- `class Tailscale(port: int, runner: Callable[[list[str], float], CompletedProcess[str]] = run_command, executable: Path | None = None)` avec :
  - `status() -> TailscaleStatus` ;
  - `serve() -> None` : lance `tailscale serve --bg --https=443 http://127.0.0.1:<port>` ;
  - `stop_serving() -> None` : lance `tailscale serve --https=443 off`.
- `find_tailscale() -> Path | None` : cherche dans le `PATH`, puis dans `%ProgramFiles%\Tailscale\tailscale.exe`.
- `serving` est vrai si `tailscale serve status --json` contient le port 443 qui renvoie vers `http://127.0.0.1:<port>`.

- [ ] **Step 1: Tests qui échouent** (faux `runner` avec des sorties JSON enregistrées)

```python
def test_not_installed(): ...                       # executable introuvable → NOT_INSTALLED
def test_running_status_gives_dns_name(): ...       # BackendState "Running", Self.DNSName "pc.tail1234.ts.net." → "pc.tail1234.ts.net"
def test_logged_out(): ...                          # "NeedsLogin" → LOGGED_OUT
def test_serve_runs_fixed_command(): ...            # argv exact, port 8123
def test_https_not_enabled_returns_consent_link(): ...  # sortie contenant https://login.tailscale.com/f/serve?node=abc, ou délai dépassé → code tailscale_https_disabled, consent_url
def test_port_must_be_valid(): ...                  # Tailscale(0) → ValueError
```

- [ ] **Step 2 à 4:** faire échouer, implémenter, puis ruff, mypy et pytest → PASS.
- [ ] **Step 5: Commit** `feat(remote): drive Tailscale Serve with fixed commands [skip ci]`

### Task 3: Requêtes à distance, API et sécurité

**Files:**
- Modify: `backend/src/minecontrol/api/security.py`
  - `LocalOnlyMiddleware` reçoit `remote_host: Callable[[], str | None]`.
  - Il accepte ce `Host` et l'origine `https://<host>`.
  - Il marque `scope["state"]["remote"] = True` pour ces requêtes.
- Create: `backend/src/minecontrol/api/remote_auth.py`, avec `RemoteSessionMiddleware`. Une requête distante sans session valide reçoit 401 `remote_login_required`, sauf :
  - `GET /api/v1/remote/session` ;
  - `POST /api/v1/remote/login` ;
  - les chemins hors `/api` et `/ws` (fichiers de l'interface).

  Le WebSocket est fermé avant l'acceptation.
- Create: `backend/src/minecontrol/api/v1/remote.py`, `backend/src/minecontrol/schemas/remote.py`
- Modify: `backend/src/minecontrol/main.py`
  - `app.state.remote_host` est chargé de la base au démarrage, puis mis à jour par les routes.
  - Ordre des middlewares : `LocalOnly` en premier, puis `RemoteSession`.
- Modify: `backend/src/minecontrol/api/v1/__init__.py`
- Test: `backend/tests/unit/test_remote_api.py`, `backend/tests/unit/test_security.py` (existant)

**Routes** (préfixe `/api/v1/remote`) :

| Route | Rôle | Réponse |
|---|---|---|
| `GET /session` | qui suis-je | `{remote: bool, authenticated: bool}` |
| `POST /login` | connexion, corps `{password, remember}` | 204 et cookie ; 401 `remote_bad_password` ; 429 `remote_locked` avec l'en-tête `Retry-After` |
| `POST /logout` | déconnexion | 204 |
| `GET /` | état | `{password_set, enabled, url, tailscale: {state, dns_name, serving}}` |
| `PUT /password` | changer le mot de passe | local seulement |
| `POST /enable` | `Tailscale.serve()`, puis `RemoteAuth.enable(dns_name)` | local seulement ; 409 `tailscale_not_ready` si Tailscale n'est pas `RUNNING` ; 502 avec `consent_url` pour `TailscaleError` |
| `POST /disable` | `stop_serving()` (erreur journalisée, sans bloquer), puis `RemoteAuth.disable()` | local seulement |

- [ ] **Step 1: Tests qui échouent** (`TestClient` avec `Host: pc.tail1234.ts.net` et `Tailscale` remplacé par un faux)

```python
def test_remote_host_refused_when_disabled(client): ...        # 400 invalid_host
def test_remote_requires_login(client): ...                    # GET /api/v1/servers → 401 remote_login_required
def test_remote_login_sets_secure_cookie(client): ...          # Set-Cookie : HttpOnly, Secure, SameSite=Strict
def test_remote_session_allows_api(client): ...                # avec le cookie → 200
def test_remote_cannot_change_settings(client): ...            # PUT /password à distance → 403 remote_local_only
def test_remote_websocket_requires_session(client): ...        # console sans cookie → fermée
def test_local_needs_no_password(client): ...                  # Host 127.0.0.1 → 200 sans cookie
def test_remote_origin_allowed(client): ...                    # Origin https://pc.tail1234.ts.net accepté, autre origine 403
def test_enable_needs_running_tailscale(client): ...           # LOGGED_OUT → 409
def test_disable_closes_sessions_even_if_tailscale_fails(client): ...
def test_frontend_files_served_without_session(client): ...    # GET / à distance → pas 401
```

- [ ] **Step 2 à 4:** faire échouer, implémenter, puis ruff, mypy et toute la suite → PASS ; `npm run -s api:types`.
- [ ] **Step 5: Commit** `feat(remote): remote requests behind a password session, local-only settings [skip ci]`

### Task 4: Interface — connexion et page « Accès à distance »

**Files:**
- Create: `frontend/src/features/remote/RemoteAccessPage.tsx`, `LoginPage.tsx` et les petits composants d'étapes.
- Modify :
  - `frontend/src/api/queries.ts` : hooks `useRemoteSession`, `useRemoteStatus`, `useSetRemotePassword`, `useEnableRemote`, `useDisableRemote`, `useRemoteLogin`, `useRemoteLogout` ;
  - `frontend/src/App.tsx` : route `remote` ; un 401 `remote_login_required` sur n'importe quelle requête affiche `LoginPage` ;
  - `frontend/src/components/layout/AppShell.tsx` : entrée « Accès à distance », icône `Globe`.
- Test: `frontend/e2e/remote.spec.ts`

**Page « Accès à distance » :** étapes numérotées, chacune cochée quand elle est faite.

| Étape | Contenu |
|---|---|
| 1 | Mot de passe, deux champs |
| 2 | Tailscale installé, sinon lien `https://tailscale.com/download/windows` |
| 3 | Connecté, sinon « Ouvrez Tailscale et connectez-vous » |
| 4 | Bouton « Activer l'accès à distance » ; si HTTPS est désactivé, lien « Autoriser HTTPS sur votre réseau Tailscale » |
| 5 | Adresse affichée, bouton « Copier », bouton « Couper l'accès » (confirmation) |

- À distance : la page est en lecture seule, avec « Se déconnecter ».
- La page a ses états de chargement, d'erreur et de Tailscale absent.

**Page de connexion :**
- champ mot de passe, case « Rester connecté », bouton « Se connecter » ;
- message d'attente avec le délai en cas de 429 ;
- utilisable à 375 px.

- [ ] **Step 1: Tests e2e qui échouent** (API simulée comme dans les autres specs)

```ts
test("guided steps reflect Tailscale state", ...)        // NOT_INSTALLED → lien de téléchargement ; RUNNING + enabled → adresse + Copier
test("remote request without session shows login", ...) // 401 remote_login_required → page de connexion → login → tableau de bord
test("lockout message shows the wait", ...)             // 429 Retry-After 120 → « Réessayez dans 2 min »
test("login page fits a 375 px phone", ...)
```

- [ ] **Step 2 à 4:** faire échouer, implémenter, puis `npx tsc -b`, `npx eslint src`, `npm run -s build`, `npm run -s check:contrast` et Playwright → PASS.
- [ ] **Step 5: Commit** `feat(remote): guided remote access page and login screen [skip ci]`

### Task 5: Essai réel, documentation, CLAUDE.md

**Files:**
- Create: `docs/adr/0031-acces-a-distance.md`
- Modify :
  - `CLAUDE.md` : règles de sécurité. Exposition permise **seulement** par Tailscale Serve vers `127.0.0.1`, avec mot de passe, désactivée par défaut ;
  - `docs/adr/README.md`, `docs/ROADMAP.md` (phase 24), `README.md` (section « Accès à distance »), `docs/ARCHITECTURE.md`.

- [ ] **Step 1: Essai réel**
  - Avec Tailscale sur ce PC, si l'utilisateur l'installe et s'y connecte (je ne le fais pas à sa place) :
    1. activer ;
    2. ouvrir l'adresse en HTTPS depuis ce PC par le nom Tailscale ;
    3. connexion ;
    4. couper ;
    5. vérifier le refus (400).
  - Sinon : essai de bout en bout avec un faux `Host` sur le backend réel (en local), et la liste des vérifications téléphone laissées à l'utilisateur.
- [ ] **Step 2:** ADR 0031 et documents.
- [ ] **Step 3: Commit** `docs(remote): ADR 0031, CLAUDE.md security rule, roadmap and README for remote access [skip ci]`
