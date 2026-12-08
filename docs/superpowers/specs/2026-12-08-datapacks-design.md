# Datapacks depuis Modrinth (phase 27) — conception

- **Date** : 2026-12-08
- **Suite de** : phase 26, statistiques des joueurs

## Intention

L'utilisateur veut enrichir ses serveurs Java avec des datapacks trouvés sur
Modrinth, sans manipuler de fichiers. Surtout pour **changer les règles de ses
mondes actuels** (recettes, mobs, outils, petites améliorations). Parfois aussi
pour **créer un nouveau monde au terrain différent** (datapacks de génération).

Les datapacks font partie du jeu de base. Ils marchent donc sur tous les
serveurs, y compris Vanilla, qui n'a aujourd'hui aucun moyen de s'enrichir
dans MineControl.

## Objectifs

- Un onglet **« Datapacks »** sur la page de chaque serveur, quel que soit son
  type (Vanilla, Paper, Fabric, NeoForge, Forge).
- Comme pour les plugins et les mods :
  - recherche dans Modrinth, avec catégories et tri ;
  - choix de la version, filtrée sur la version Minecraft du serveur ;
  - fichier vérifié par son empreinte avant d'être installé ;
  - liste des datapacks installés : désactiver, réactiver, vérifier les mises
    à jour, mettre à jour, supprimer (avec confirmation).
- Les datapacks ajoutés à la main dans le dossier sont listés aussi.
- **« Appliquer maintenant »** quand le serveur tourne : envoie `reload` à la
  console, les nouvelles règles marchent sans redémarrer.
- **Datapacks de génération** (catégorie Modrinth `worldgen`) signalés :
  - serveur jamais lancé (monde pas encore créé) : ils s'appliqueront à tout
    le monde ;
  - monde existant : seules les zones jamais explorées seront touchées, et il
    faut redémarrer (le `reload` ne suffit pas).

## Non-objectifs

- Repartir sur un monde neuf depuis l'onglet (approche C, écartée pour
  l'instant : opération destructrice ; les sauvegardes, l'explorateur de
  fichiers ou un nouveau serveur le permettent déjà).
- Les packs de ressources (textures, sons) : ils concernent le jeu des
  joueurs.
- Les datapacks hors Modrinth (Planet Minecraft, sites personnels) dans le
  catalogue. Ils restent possibles en les déposant à la main dans le dossier.
- Les serveurs avant la 1.13 : les datapacks n'existent pas. L'onglet le dit.
- Installer les dépendances d'un datapack d'office : elles sont signalées,
  comme pour les plugins.

## Anti-objectifs

- Installer un fichier non vérifié, ou un datapack que le serveur ne chargera
  pas (version Minecraft non prise en charge).
- Un datapack « désactivé » que Minecraft charge quand même.
- Laisser croire qu'un datapack de génération a changé un monde déjà exploré.

## Approches

- **A. Onglet « Datapacks » sur tous les serveurs** (choisie) : réutilise le
  catalogue, l'installeur et la liste des plugins et des mods ; seul onglet
  qui serve aussi aux serveurs Vanilla.
- **B. Section datapacks dans les onglets Plugins et Mods** : écartée, un
  serveur Vanilla n'a aucun de ces onglets et les fichiers ne vont pas au même
  endroit.
- **C. A et « Repartir sur un monde neuf »** : écartée pour l'instant (voir
  non-objectifs).

## Conception

### Où vont les fichiers

- Dossier : `<dossier du serveur>/<level-name>/datapacks/`, `level-name` lu
  dans `server.properties` (`world` par défaut), comme les statistiques. Le
  dossier est créé à la première installation, même si le monde n'existe pas
  encore : Minecraft charge alors les datapacks dès la création du monde.
- Un datapack est un `.zip` contenant `pack.mcmeta` à la racine, ou un
  dossier contenant `pack.mcmeta` (ajouté à la main).
- **Désactiver :**
  - un `.zip` devient `.zip.disabled` (Minecraft ne lit que les `.zip`) ;
  - un dossier est déplacé dans `<level-name>/datapacks-disabled/` : renommé
    sur place, Minecraft le chargerait encore.

### Catalogue (Modrinth seulement)

- Projets de type `datapack`, versions dont les chargeurs comprennent
  `datapack` et dont les versions de jeu comprennent celle du serveur.
  Beaucoup de projets publient aussi une version mod (Fabric…) : seules les
  versions `datapack` sont proposées.
- Fichier : le fichier principal `.zip` de la version, sur `cdn.modrinth.com`,
  sha512 vérifié, taille annoncée respectée ; il doit contenir
  `pack.mcmeta`.
- Catégorie `worldgen` conservée pour signaler les datapacks de génération.

### Installation et suivi

- Même installeur que les plugins et les mods (téléchargement dans le cache,
  vérification, déplacement sous verrou, version relue dans le catalogue).
- Les datapacks installés sont retenus en base, comme les plugins (projet,
  version, empreinte, génération ou non) ; migration `0016`. Le choix entre
  une table à part et la table des plugins avec une colonne de type est
  laissé au constructeur.
- Mises à jour : vérifiées à la demande, seulement proposées.

### Appliquer

- Serveur arrêté : rien à faire, ils seront chargés au prochain démarrage.
- Serveur en marche : un bandeau « Changements à appliquer » avec le bouton
  « Appliquer maintenant » (commande `reload` dans la console). Le bandeau ne
  propose que le redémarrage quand un datapack de génération a changé.
- `reload` découvre et active les nouveaux datapacks ; un datapack retiré par
  `/datapack disable` en jeu reste désactivé par Minecraft (à vérifier lors
  de l'essai réel et à expliquer si besoin).

### Interface

- Onglet « Datapacks » (icône dédiée), après Plugins ou Mods.
- Même présentation que Plugins et Mods : catalogue, versions, liste
  installée, états de chargement, vide, erreur.
- Version avant 1.13 : un message à la place de l'onglet.

## Laissé au constructeur

- Les catégories proposées (celles de Modrinth pour les datapacks).
- Table à part ou partagée pour les datapacks installés.
- Comment repérer le « changement à appliquer » (en mémoire, depuis le
  démarrage du serveur, suffit).
