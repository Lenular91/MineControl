# 0034 – Datapacks depuis Modrinth

- **Statut** : acceptée, implémentée (phase 27) — 2026-12-08
- **Précise** : [ADR 0020](0020-plugins-paper.md) (catalogue et installation
  vérifiée, réutilisés) et [ADR 0006](0006-sqlite-et-migrations.md)
  (migration `0016`)
- **Conception** : [datapacks](../superpowers/specs/2026-12-08-datapacks-design.md)

## Contexte

L'utilisateur veut enrichir ses serveurs avec des datapacks : surtout pour
changer les règles de ses mondes actuels, parfois pour un nouveau monde au
terrain différent. Les datapacks font partie du jeu depuis la 1.13 : ils
marchent sur tous les serveurs, y compris Vanilla, qui n'avait aucun moyen
de s'enrichir dans MineControl.

## Approches considérées

- **Onglet « Datapacks » sur tous les serveurs** (choisie).
- **Section dans les onglets Plugins et Mods** : écartée, Vanilla n'en a pas
  et les fichiers ne vont pas au même endroit.
- **Bouton « Repartir sur un monde neuf »** : écarté pour l'instant
  (opération destructrice, déjà possible autrement).

## Décision

### Dossier (`services/datapacks.py`)

- `<level-name>/datapacks/` : archives `.zip` avec `pack.mcmeta` à la racine,
  et dossiers ajoutés à la main. Seuls `pack.mcmeta` (64 Kio au plus) et la
  liste des entrées sont lus.
- Désactiver : `.zip` → `.zip.disabled` (Minecraft ne lit que les `.zip`) ;
  un dossier part dans `<level-name>/datapacks-disabled/`, car renommé sur
  place il serait encore chargé.
- Génération du monde : un pack avec `data/<ns>/worldgen`, `dimension` ou
  `dimension_type`.
- Avant la 1.13 (sortie avant le 2018-07-18) : `datapacks_not_supported`.
- Ces deux dossiers sont les seuls du monde modifiables serveur lancé
  (`LIVE_WORLD_FOLDERS` dans `file_manager.py`) : Minecraft ne les lit qu'au
  démarrage et au `reload`.

### Catalogue et installation (`services/datapack_installer.py`)

- `PluginCatalog` avec la cible `DATAPACK_CATALOG` : Modrinth seulement,
  chargeur `datapack`, version du serveur, fichier `.zip`. Beaucoup de
  projets publient aussi des versions mod : elles ne sont pas proposées.
  La catégorie Modrinth `worldgen` donne le badge « Génération du monde ».
- SHA-512 et taille vérifiés ; une archive sans `pack.mcmeta` racine est
  refusée (`not_a_datapack`). Le dossier est créé si le monde n'existe pas
  encore : Minecraft charge alors les datapacks dès sa création.
- Table `installed_datapacks` (migration `0016`) : projet, version, fichier,
  taille, SHA-512. Mises à jour vérifiées à la demande, jamais d'office.

### Appliquer (`services/datapack_changes.py`)

- Un changement fait serveur lancé est noté en mémoire. « Appliquer
  maintenant » envoie `reload` par `Lifecycle.send_internal`.
- Un changement touchant la génération du monde demande un redémarrage
  (`datapacks_need_restart`) : `reload` ne régénère rien.
- Le démarrage d'un serveur efface ce qui attendait.

### Interface

- Onglet « Datapacks » après Plugins ou Mods : liste (archives, dossiers,
  origine, génération, problèmes), catalogue et versions partagés avec les
  plugins, bandeau « Changements à appliquer ».

## Conséquences

- Essai réel (dossier isolé, serveur 1.21.4 jamais lancé) : Terralith
  (génération) et Graves (règles) cherchés, installés et vérifiés depuis
  Modrinth ; Graves désactivé ensuite.
- Pas d'essai sur un vrai serveur lancé : il aurait fallu accepter le CLUF
  Minecraft à la place de l'utilisateur. Le `reload` réel (nouveaux packs
  activés, pack retiré par `/datapack disable` qui le reste) est à vérifier
  sur un de ses serveurs, avec son accord.
