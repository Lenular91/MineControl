# Faire rejoindre des amis — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un serveur « Ouvert aux amis » voit son port ouvert sur la box par UPnP tant qu'il tourne, avec l'adresse à donner affichée.

**Architecture:** Un client UPnP IGD minimal (SSDP, puis SOAP par `httpx2`). Un gestionnaire `FriendsAccess` s'abonne au démarrage et à l'arrêt des processus, renouvelle les baux et nettoie au lancement. Une carte dans la page du serveur.

**Tech Stack:** Python (socket, `xml.etree`, `httpx2`), SQLAlchemy et Alembic, FastAPI, React.

**Spec:** `docs/superpowers/specs/2026-12-08-jouer-avec-des-amis-design.md`

## Global Constraints

- **Option :** `open_to_friends` est désactivée par défaut (migration `0014`). Seul le port Minecraft du serveur est ouvert, jamais MineControl.
- **Redirection :**
  - TCP, port externe d'abord égal au port du serveur, puis jusqu'à 20 ports suivants si pris ;
  - bail de 3600 s, renouvelé toutes les 1800 s ;
  - description `MineControl <8 premiers caractères de l'id>`.
- **Adresse publique :** celle donnée par `GetExternalIPAddress`. Si elle est privée (10/8, 172.16/12, 192.168/16) ou partagée (100.64/10), c'est l'erreur `upnp_no_public_address`. Aucune requête extérieure.
- **Sécurité UPnP :**
  - description et contrôle de la box seulement sur une adresse du réseau local (privée), sinon c'est ignoré ;
  - XML limité à 64 Kio.
- **Démarrage du serveur :** l'ouverture ne le bloque jamais ; un échec est seulement affiché.
- **Pare-feu Windows :**
  - `ShellExecuteW(None, "runas", "netsh", <arguments fixes>)`, avec le nom nettoyé des guillemets et le port entier ;
  - interdit à distance (403 `remote_local_only`).
- **Langue :** textes visibles en français ; code et commentaires en anglais.
- **Commits :** se terminent par `[skip ci]` et la ligne `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Plantage de MineControl** avec des redirections ouvertes : retirées au lancement suivant. → Tâche 2 `test_leftover_mappings_are_removed_at_startup`.
2. **Port pris sur la box par un autre appareil** : le port suivant est pris, et l'adresse le montre. → Tâche 1 `test_taken_port_moves_to_the_next`.
3. **Box qui répond en XML énorme ou hors réseau local** : ignorée. → Tâche 1 `test_igd_outside_lan_is_ignored`.
4. **Option décochée pendant que le serveur tourne** : fermeture immédiate. → Tâche 2 `test_turning_off_closes_now`.
5. **Arrêt de MineControl** : toutes les redirections sont fermées. → Tâche 2 `test_shutdown_closes_everything`.

---

### Task 1: Client UPnP

**Files:**
- Create: `backend/src/minecontrol/services/upnp.py`
- Test: `backend/tests/unit/test_upnp.py`

**Interfaces — Produces:**
- `class UpnpError(ServiceError)`, avec les codes :
  - `upnp_not_found` : aucune box UPnP ;
  - `upnp_no_public_address` ;
  - `upnp_port_unavailable` : 21 ports pris ;
  - `upnp_failed`.
- `@dataclass(frozen=True) Gateway(control_url: str, service_type: str, local_ip: str)`
- `discover(timeout: float = 2.0) -> Gateway` : SSDP `M-SEARCH` vers `239.255.255.250:1900` (ST `urn:schemas-upnp-org:device:InternetGatewayDevice:1`), puis lecture de la description.
- `class Igd(gateway: Gateway, client: httpx2.Client)` avec :
  - `external_ip() -> str` : lève `upnp_no_public_address` si l'adresse est privée ou partagée ;
  - `mapping_owner(external_port: int) -> str | None` : client interne ou `None` ;
  - `add(external_port: int, internal_port: int, description: str, lease: int) -> None` ;
  - `delete(external_port: int) -> None` ;
  - `mappings() -> list[Mapping]` : par `GetGenericPortMappingEntry`, index 0.. jusqu'à l'erreur ;
  - `open_port(internal_port: int, description: str) -> int` : premier port externe libre, ou déjà à ce PC avec cette description, parmi `port..port+20`.
- `parse_ssdp(response: bytes) -> str | None` (LOCATION), `parse_description(xml: bytes, base_url: str) -> tuple[str, str] | None` (URL de contrôle, type de service).

- [ ] **Step 1: Tests qui échouent** (`httpx2.MockTransport` qui joue la box ; XML enregistrés)

```python
def test_parse_ssdp_location(): ...
def test_parse_description_finds_wan_ip_connection(): ...   # aussi WANPPPConnection
def test_external_ip(): ...
def test_private_or_shared_external_ip_is_refused(): ...    # 100.72.1.2, 192.168.1.1 → upnp_no_public_address
def test_add_sends_the_right_soap(): ...                     # NewExternalPort, NewInternalClient=local_ip, NewProtocol TCP, NewLeaseDuration 3600
def test_taken_port_moves_to_the_next(): ...                 # 25565 à 192.168.1.50 → 25566 obtenu
def test_own_mapping_is_reused(): ...                        # déjà à ce PC avec la même description → même port
def test_no_free_port(): ...                                 # 21 pris → upnp_port_unavailable
def test_igd_outside_lan_is_ignored(): ...                   # LOCATION http://8.8.8.8/... → ignorée
def test_huge_description_is_refused(): ...                  # > 64 Kio → ignorée
```

- [ ] **Step 2 à 4:** faire échouer, implémenter, puis ruff, mypy et pytest → PASS.
- [ ] **Step 5: Commit** `feat(friends): minimal UPnP client to open a port on the box [skip ci]`

### Task 2: Option par serveur et gestionnaire des ouvertures

**Files:**
- Create: `backend/src/minecontrol/db/migrations/versions/20261208_0014_open_to_friends.py`
- Modify: `backend/src/minecontrol/db/models.py` : `Server.open_to_friends: bool`, `server_default "0"`.
- Create: `backend/src/minecontrol/services/friends.py`
- Modify: `backend/src/minecontrol/services/processes.py` : `start_listeners: list[Callable[[str], None]]`, appelés après un lancement réussi, hors du verrou ; `exit_listeners` existe déjà.
- Modify: `backend/src/minecontrol/main.py` : création, branchement, nettoyage au démarrage et fermeture à l'arrêt, avant `processes.shutdown`.
- Test: `backend/tests/unit/test_friends.py`, `backend/tests/unit/test_models.py` (migration)

**Interfaces — Produces:**
- `class FriendsState(StrEnum)` : `CLOSED`, `OPENING`, `OPEN`, `FAILED`.
- `@dataclass FriendsStatus(state, address: str | None, external_port: int | None, error_code: str | None, error_message: str | None)` : `address` vaut `ip`, ou `ip:port` si le port n'est pas 25565.
- `class FriendsAccess(database, igd_factory: Callable[[], Igd] = default_igd, clock=time.monotonic)` avec :
  - `status(server_id) -> FriendsStatus` ;
  - `on_start(server_id)` : si l'option est activée, ouvre en arrière-plan ;
  - `on_exit(server_id, reason)` : ferme ;
  - `set_open(server_id, open: bool, running: bool)` : enregistre et ouvre ou ferme tout de suite si le serveur tourne ;
  - `cleanup(running_ids: set[str])` : retire les `MineControl …` des serveurs arrêtés ;
  - `renew()` : appelé par un fil toutes les 1800 s ;
  - `shutdown()` : ferme tout.
- Les opérations UPnP se font dans un fil, une à la fois par serveur. Une erreur met l'état à `FAILED` avec son code et son message.

- [ ] **Step 1: Tests qui échouent** (faux `Igd` en mémoire)

```python
def test_open_on_start_when_enabled(): ...           # OPEN, address "86.1.2.3"
def test_nothing_when_disabled(): ...                # CLOSED, aucun appel
def test_address_shows_a_non_default_port(): ...     # port 25566 → "86.1.2.3:25566"
def test_close_on_exit(): ...
def test_turning_off_closes_now(): ...
def test_failure_is_reported_not_raised(): ...       # upnp_not_found → FAILED + message
def test_renew_re_adds_open_mappings(): ...
def test_leftover_mappings_are_removed_at_startup(): ...  # seulement "MineControl …" des serveurs arrêtés
def test_shutdown_closes_everything(): ...
```

- [ ] **Step 2 à 4:** faire échouer, implémenter, puis ruff, mypy et toute la suite → PASS.
- [ ] **Step 5: Commit** `feat(friends): open and close a server's port with its lifecycle [skip ci]`

### Task 3: API

**Files:**
- Create: `backend/src/minecontrol/api/v1/friends.py`, `backend/src/minecontrol/schemas/friends.py`
- Create: `backend/src/minecontrol/services/firewall.py` : `allow_port(name: str, port: int) -> None` via `ShellExecuteW` `runas` ; refus de l'utilisateur → `FirewallError("firewall_cancelled")`.
- Modify: `backend/src/minecontrol/api/v1/__init__.py`, `ServerResponse` (champ `open_to_friends`).
- Test: `backend/tests/unit/test_friends_api.py`, `backend/tests/unit/test_firewall.py`

**Routes :**

| Route | Réponse |
|---|---|
| `GET /api/v1/servers/{id}/friends` | `{open_to_friends, state, address, external_port, error_code, error_message}` |
| `PUT /api/v1/servers/{id}/friends`, corps `{open: bool}` | le même |
| `POST /api/v1/servers/{id}/friends/firewall` | 204 ; local seulement (403 à distance) ; 409 `firewall_cancelled` |

- [ ] **Step 1: Tests qui échouent** : routes, 404 pour un serveur inconnu, 403 à distance pour le pare-feu, arguments exacts passés à `ShellExecuteW` (fonction remplacée).
- [ ] **Step 2 à 4:** ruff, mypy, pytest → PASS ; `npm run -s api:types`.
- [ ] **Step 5: Commit** `feat(friends): API to open a server to friends and allow it in the firewall [skip ci]`

### Task 4: Carte « Jouer avec des amis »

**Files:**
- Create: `frontend/src/features/servers/friends/FriendsCard.tsx`
- Modify :
  - `frontend/src/features/servers/ServerPage.tsx` : la carte dans la colonne du serveur, sous les actions ;
  - `frontend/src/api/queries.ts` : `useFriends(serverId)`, interrogé toutes les 3 s pendant `OPENING`, `useSetFriends`, `useAllowFirewall`.
- Test: `frontend/e2e/server-friends.spec.ts`

**Contenu de la carte :**
- l'option « Ouvert aux amis » ;
- l'état :
  - « Fermé » ;
  - « Ouverture… » ;
  - « Ouvert », avec l'adresse et « Copier » ;
  - « Impossible », avec le message et l'aide.
- Selon le code d'erreur :
  - `upnp_not_found` : « Activez l'UPnP dans l'interface de votre box (souvent dans Réseau ou NAT), puis redémarrez le serveur » ;
  - `upnp_no_public_address` : « Votre connexion n'a pas d'adresse publique (connexion partagée, 4G/5G) : vos amis ne peuvent pas vous rejoindre directement ».
- « Serveur arrêté : l'adresse apparaîtra au démarrage » quand l'option est cochée et le serveur arrêté.
- Une suggestion de whitelist avec un lien vers l'onglet Joueurs quand `white-list` est faux. Elle s'appuie sur les propriétés déjà chargées, sinon elle n'apparaît pas.
- Le bouton « Autoriser dans le pare-feu Windows », caché à distance.

- [ ] **Step 1: Tests e2e qui échouent** : fermé, ouverture, ouvert avec Copier, adresse avec port, aide UPnP, pas d'adresse publique, bouton pare-feu caché à distance.
- [ ] **Step 2 à 4:** `tsc`, `eslint`, build, contrastes, Playwright → PASS.
- [ ] **Step 5: Commit** `feat(friends): play with friends card on the server page [skip ci]`

### Task 5: Essai réel et documentation

- [ ] **Step 1: Essai réel**
  - Découverte UPnP et `GetExternalIPAddress` sur le réseau de l'utilisateur : en lecture seule, sans rien ouvrir.
  - Ouverture puis fermeture d'un port de test, seulement avec l'accord de l'utilisateur.
- [ ] **Step 2:** ADR 0032. Mettre à jour `docs/adr/README.md`, `docs/ROADMAP.md` (phase 25), `README.md` (« Jouer avec des amis ») et `docs/ARCHITECTURE.md`.
- [ ] **Step 3: Commit** `docs(friends): ADR 0032, roadmap and README for playing with friends [skip ci]`
