# 0005 – Protection de l'API locale

- **Statut** : acceptée — 2026-12-04

## Contexte

Écouter sur 127.0.0.1 bloque l'accès depuis le réseau, mais pas depuis un site
web ouvert dans le navigateur de l'utilisateur :
- **DNS rebinding** : `evil.example` se fait résoudre en 127.0.0.1 et devient
  « même origine » ;
- **requêtes d'autres sites** : formulaires, `fetch` et surtout les
  WebSockets, que CORS ne protège pas.

## Décision

Un middleware ASGI (`LocalOnlyMiddleware`), appliqué aux requêtes HTTP et
WebSocket :
- **`Host`** : il doit désigner une adresse locale (`127.0.0.1`, `localhost`,
  `[::1]`), sinon réponse 400 ;
- **`Origin`** : si elle est présente, elle doit être exactement
  `http://<adresse locale>:<port de MineControl ou de Vite>`, sinon 403 ;
  une connexion WebSocket refusée est fermée avec le code 1008 ;
- une requête sans `Origin` (curl, scripts, GET de la même origine) est
  acceptée.

Le port réellement utilisé est transmis à `Settings` (via `MINECONTROL_PORT`)
pour que la liste des origines autorisées soit juste.

## Conséquences

Il n'y a pas d'authentification au MVP : tout logiciel local peut appeler
l'API, comme pour n'importe quel outil local. Rendre MineControl accessible à
distance demandera une authentification et un nouvel ADR.
