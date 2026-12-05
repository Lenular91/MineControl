# 0020 – Plugins des serveurs Paper

- **Statut** : acceptée, implémentée (phase 13) — 2026-12-05
- **Précise** : [ADR 0019](0019-configuration-et-fichiers.md) (changements de
  fichiers sous le verrou des sauvegardes) et
  [ADR 0012](0012-sources-et-cache-du-catalogue.md) (sources de confiance)

## Contexte

Les spécifications (P1) demandent la gestion des plugins. La phase 13 devait
trancher :

- d'où viennent les plugins, et comment s'assurer qu'un fichier téléchargé
  est bien celui que la source a publié ;
- comment désactiver un plugin sans le perdre ;
- comment proposer les mises à jour sans rien changer dans le dos de
  l'utilisateur.

Seul Paper charge des plugins : un serveur Vanilla n'en a pas. Les mods
(Fabric, NeoForge…) relèvent d'une autre phase.

## Décision

### Ce que MineControl lit dans `plugins/`

- Un plugin est un `.jar` placé directement dans `plugins/` ; les liens et
  jonctions sont ignorés.
- Son nom, sa version, ses auteurs et ses dépendances viennent de
  `paper-plugin.yml` (lu en premier) ou de `plugin.yml`. Le jar n'est jamais
  exécuté ni extrait : seule cette entrée est lue, 256 Kio au plus, avec le
  chargeur YAML `BaseLoader` de PyYAML. Il ne produit que des textes, des
  listes et des dictionnaires : aucun objet n'est construit à partir du
  fichier.
- La liste signale :
  - un fichier illisible ou sans descripteur (une bibliothèque, ou un mod) ;
  - une dépendance requise absente ou désactivée ;
  - deux fichiers actifs pour le même plugin.

### Activer, désactiver, supprimer

- Choix validé : désactiver renomme `x.jar` en `x.jar.disabled`. Paper
  l'ignore, le fichier garde sa place et son dossier de réglages.
- Supprimer est confirmé par le nom du fichier. Le dossier de réglages du
  plugin reste.
- Ces changements passent par `FileManager.guard` : mêmes vérifications et
  même verrou que le gestionnaire de fichiers. Ils sont permis serveur en
  marche et pris en compte au prochain démarrage. Un jar chargé par le
  serveur est verrouillé par Windows : `server_files_in_use`.

### Catalogue : Modrinth et Hangar

- Choix validé : Modrinth (`api.modrinth.com`) et Hangar
  (`hangar.papermc.io`, le dépôt de PaperMC).
- Recherche filtrée par la version de Minecraft du serveur :
  - Modrinth : projets de type `plugin` pour les loaders `paper`, `spigot` ou
    `bukkit`, que Paper charge tous ;
  - Hangar : plateforme `PAPER`.
- Rien n'est mis en cache : chaque recherche est faite à la demande. Les deux
  sources sont interrogées séparément : si l'une ne répond pas, les
  résultats de l'autre restent affichés.
- L'interface n'affiche pas les icônes des plugins : la page ne contacte
  aucun autre site que MineControl. Les liens vers la page d'un plugin
  s'ouvrent dans un nouvel onglet.

### Installation vérifiée

- Le navigateur n'envoie que la source, le plugin et la version choisie. Le
  backend redemande cette version au catalogue, pour la version de Minecraft
  du serveur, et n'utilise que ce qu'il y lit.
- Le fichier est téléchargé :
  - en HTTPS, seulement depuis `cdn.modrinth.com` ou `hangarcdn.papermc.io`,
    redirections comprises ;
  - dans la limite de la taille annoncée (256 Mio au plus) ;
  - et doit correspondre à l'empreinte publiée (SHA-512 pour Modrinth,
    SHA-256 pour Hangar), sinon `checksum_mismatch`.
- Une version hébergée ailleurs (lien externe de Hangar) n'a pas d'empreinte :
  elle est affichée avec son lien, jamais installée par MineControl.
- Le téléchargement se fait dans `cache/uploads`, sans verrou. Le fichier doit
  ensuite être un plugin (descripteur lisible), puis il est déplacé dans
  `plugins/` sous le verrou, après de nouvelles vérifications :
  - pas de fichier du même nom, activé ou non ;
  - pas déjà le même plugin, installé par MineControl ou ajouté à la main.
- La table `installed_plugins` (migration `0006`) garde l'origine de chaque
  plugin installé : source, projet, version, fichier, taille et empreinte.
  Une ligne dont le jar a été supprimé à la main est oubliée à la
  réinstallation suivante.
- Les dépendances requises sont signalées après l'installation, jamais
  installées d'office.

### Mises à jour

- Choix validé : vérifiées et proposées, jamais appliquées seules.
- La vérification ne concerne que les plugins installés par MineControl. Elle
  propose la version la plus récente :
  - installable ;
  - publiée après la version installée ;
  - aussi stable qu'elle : une version stable n'est jamais remplacée par une
    bêta.

  Elle ne télécharge ni ne modifie rien. Une source qui ne répond pas est
  signalée plugin par plugin.
- Une mise à jour, demandée par l'utilisateur :
  - est vérifiée comme une installation ;
  - doit contenir le même plugin (`plugin_mismatch` sinon) ;
  - garde son état activé ou désactivé, sans toucher au dossier de réglages.

  L'ancien jar est mis de côté jusqu'à ce que le nouveau soit en place, puis
  remis s'il le faut. Un jar chargé par le serveur en marche ne peut pas être
  remplacé : il faut l'arrêter.
- Un plugin ajouté à la main se met à jour à la main.

### API et interface

- `GET /api/v1/servers/{id}/plugins` : la liste.
- `PUT …/plugins/state` : activer ou désactiver.
- `DELETE …/plugins?file=&confirm=` : supprimer.
- `GET …/plugins/catalog?query=&source=&offset=` : recherche.
- `GET …/plugins/catalog/{source}/{projet}/versions` : versions compatibles.
- `POST …/plugins/install` : installation.
- `GET …/plugins/updates` : vérification des mises à jour.
- `POST …/plugins/update` : mise à jour.
- Événements : `plugins.installed`, `plugins.updated`, `plugins.enabled`,
  `plugins.disabled`, `plugins.deleted`.
- Page serveur : section « Plugins » avec deux onglets, « Installés » et
  « Catalogue ». Pour un serveur Vanilla, elle explique que les plugins
  demandent Paper.

## Options écartées

- **CurseForge** : son API demande une clé, et des auteurs y interdisent le
  téléchargement par d'autres outils.
- **SpigotMC** : pas d'API officielle de téléchargement, et beaucoup de
  fichiers sont hébergés ailleurs, sans empreinte.
- **Désactiver en déplaçant dans un sous-dossier** : le plugin perd sa place
  et on risque des doublons de noms ; le renommage suffit.
- **Mises à jour automatiques** : une nouvelle version peut changer la
  configuration ou casser une dépendance. C'est à l'utilisateur de choisir le
  moment.
- **Installer les dépendances d'office** : les noms ne correspondent pas
  toujours entre les sources, et l'utilisateur doit savoir ce qu'il installe.
- **Afficher les icônes des plugins** : chaque affichage enverrait une
  requête vers Modrinth ou Hangar depuis le navigateur.

## Conséquences

- MineControl a une dépendance de plus, PyYAML ([ADR 0004](0004-outillage-et-dependances.md)),
  utilisée seulement avec `BaseLoader`.
- Les hôtes de confiance s'étendent à `api.modrinth.com`,
  `hangar.papermc.io`, `cdn.modrinth.com` et `hangarcdn.papermc.io`.
- Hangar limite le nombre de requêtes (20 toutes les 5 s) : vérifier les mises
  à jour de nombreux plugins d'un coup peut échouer pour certains, signalés
  comme non vérifiés.
- Une empreinte vérifiée prouve que le fichier est celui publié par la
  source, pas que le plugin est sûr. Le choix d'un plugin reste celui de
  l'utilisateur.
