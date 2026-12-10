# 0038 – Serveur optimisé dès la création

- **Statut** : acceptée, implémentée (phase 31) — 2026-12-10
- **Précise** : [ADR 0021](0021-diagnostic-et-performances.md) (réglages de
  performance) et [ADR 0024](0024-serveurs-fabric-et-mods.md) (mods installés
  par le job d'installation, comme Fabric API)
- **Précisée par** : [ADR 0039](0039-pre-generation.md) (Chunky installé par
  le même job)
- **Conception** : [serveur optimisé](../superpowers/specs/2026-12-10-serveur-optimise-design.md)

## Contexte

Un serveur Minecraft peut être nettement plus fluide et consommer moins de
mémoire avec quelques mods qui ne changent pas le jeu. L'utilisateur veut un
serveur le plus optimisé possible dès sa création, sans que ses amis aient
quoi que ce soit à installer : pour Vanilla, ils se connectent avec le
launcher officiel.

## Approches considérées

- **Mods de performance installés par le job d'installation, Vanilla sur
  Fabric** (choisie) : gain réel, aucun mod chez les joueurs (tous
  « facultatifs » côté client sur Modrinth).
- **Réglages seulement (`server.properties`, options Java)** : écartée seule,
  gain trop faible ; gardée en complément.
- **Paper à la place de Vanilla** : écartée, Paper change certains
  comportements du jeu (fermes, mécaniques) ; il reste proposé à part.

## Décision

### Les mods (`services/performance_mods.py`)

| Mod | Rôle | Fabric | NeoForge | Forge | Modrinth |
|---|---|---|---|---|---|
| Lithium | calculs du jeu | oui | oui | — | `gvQqBUqZ` |
| FerriteCore | mémoire | oui | oui | oui | `uXXizFIs` |
| Krypton | réseau | oui | — | — | `fQEb0iXm` |
| ModernFix | démarrage, mémoire | oui | oui | oui | `nmDcB62a` |

- Table écrite dans le code (choix vérifiés), pas cherchée. C2ME est écarté
  (plus de mémoire, comportement plus éloigné de Vanilla).
- Pour chaque mod : la version la plus récente pour le loader et la version
  du jeu (release, puis beta, puis alpha), téléchargée depuis le CDN de
  Modrinth, vérifiée par SHA-512, lue par le lecteur du loader avant d'aller
  dans `mods/`, enregistrée comme un mod du catalogue (mises à jour
  proposées). Une dépendance requise absente est installée de la même façon.
- Un mod sans version est sauté, un échec est noté : l'installation du
  serveur réussit toujours. Événements `mods.performance_installed` (info,
  avec les mods sautés) et `mods.performance_failed` (avertissement).
- Un mod déjà enregistré pour le serveur n'est pas réinstallé.

### Vanilla optimisé

- Vanilla avec « Serveur optimisé » et une version couverte par Fabric :
  serveur **Fabric** (loader stable) marqué `vanilla_optimized` (migration
  `0017`), sans Fabric API sauf si un mod la demande. Logo Vanilla, libellé
  « Vanilla optimisé ». Le champ suit l'export et l'import (absent : faux).
- Version sans Fabric : serveur Vanilla pur.

### Réglages

- `sync-chunk-writes=false` (chunks écrits sans bloquer le tick ; les
  sauvegardes couvrent le risque d'une coupure de courant) et
  `view-distance=12`. `simulation-distance` reste à 10.
- Écrits seulement si la clé n'est pas déjà dans `server.properties` : une
  réinstallation ne défait pas un réglage de l'utilisateur.

### API et assistant

- `POST /api/v1/servers` : `optimized` (faux par défaut dans l'API, coché
  par défaut dans l'assistant), ignoré pour Paper et les modpacks.
- `GET /api/v1/catalog/performance?software=&minecraft_version=` : le
  loader utilisé (`fabric` pour Vanilla), chaque mod et s'il existe pour la
  version, `reachable` faux si Modrinth n'a pas répondu.
- Étape Version : case « Serveur optimisé (recommandé) » avec la liste des
  mods ; grisée si aucun mod n'existe ; « Liste vérifiée à l'installation »
  si Modrinth est injoignable. Récapitulatif : « Optimisation ».

## Conséquences

- Les nouveaux serveurs sont plus fluides et plus légers sans rien à faire
  pour les joueurs ; les serveurs existants ne changent pas.
- Un Vanilla optimisé est un serveur Fabric : l'onglet Mods reste
  disponible, et un mod requis chez les joueurs y est signalé.
- Phase suivante : pré-génération du monde (phase 32).
