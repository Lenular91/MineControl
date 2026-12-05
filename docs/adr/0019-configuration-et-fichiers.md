# 0019 – Configuration et fichiers des serveurs

- **Statut** : acceptée, implémentée (phase 12) — 2026-12-05
- **Précise** : [ADR 0014](0014-creation-et-cycle-de-vie-des-serveurs.md)
  (clés de `server.properties` gérées par MineControl) et
  [ADR 0003](0003-dossier-de-donnees.md) (`cache/uploads`)

## Contexte

Les spécifications (P1) demandent la modification des configurations et la
gestion des fichiers. La phase 12 devait trancher :

- comment modifier `server.properties` sans casser un réglage ni ce que
  MineControl écrit lui-même ;
- ce que permet le gestionnaire de fichiers, sans jamais sortir du dossier du
  serveur ;
- ce qui est possible pendant que le serveur tourne.

## Décision

### `server.properties` : formulaire et « autres clés »

- Choix validé : un formulaire pour les clés connues, plus une partie
  « Autres » en texte libre pour toutes les autres clés.
- Une cinquantaine de clés de Minecraft (1.7 à aujourd'hui) ont un type
  (oui/non, nombre avec ses limites, texte) et une catégorie (jeu, monde,
  joueurs, réseau, avancé). Le backend vérifie chaque valeur avant d'écrire.
  L'interface donne leur nom en français, une aide, et un avertissement pour
  les valeurs qui affaiblissent la sécurité (`online-mode=false`,
  `enable-rcon=true`).
- La liste ne dépend pas de la version : une clé connue n'est affichée que si
  le fichier la contient. Chaque version montre donc ses propres clés, une
  fois que Minecraft a écrit le fichier, au premier démarrage. Avant, on peut
  seulement ajouter des clés.
- Les autres clés (plugins, versions plus récentes) se modifient, s'ajoutent
  et se suppriment en texte : un nom de lettres, chiffres, `.`, `-` et `_`,
  une valeur sur une ligne, sans caractère de contrôle, de 1 000 caractères au
  plus.
- Les clés que MineControl écrit lui-même ne sont jamais modifiées ici :
  - port, joueurs, mode, difficulté et MOTD, qui se changent dans la
    configuration du serveur ;
  - `management-server-*` (MSMP), réécrites à chaque démarrage.
- Le mot de passe RCON n'est jamais renvoyé à l'interface, seulement s'il est
  défini. Un champ vide le garde.
- Seules les valeurs changées sont écrites. Les commentaires et les autres
  lignes restent tels quels, et le fichier reste en ASCII.

### Gestionnaire de fichiers

- Choix validé : parcourir, télécharger, éditer les fichiers texte, envoyer,
  créer, renommer et supprimer.
- Chemins : des noms séparés par `/`, relatifs au dossier du serveur. Chaque
  nom est contrôlé : ni `..`, ni chemin absolu, ni lecteur, ni flux NTFS, ni
  nom réservé de Windows. Aucun lien ni jonction n'est suivi, même vers
  l'intérieur du dossier : ils sont affichés, sans pouvoir être ouverts,
  renommés ni supprimés. Le chemin résolu est vérifié une dernière fois.
- Lecture :
  - un dossier liste au plus 2 000 éléments, les dossiers d'abord ;
  - un fichier texte fait au plus 1 Mio ; il est lu en UTF-8 (avec ou sans
    BOM) ou en Latin-1 (anciennes versions) ;
  - un téléchargement est toujours une pièce jointe
    (`application/octet-stream`, `nosniff`), jamais affichée : un `.html` du
    serveur ne peut pas s'exécuter dans l'origine de MineControl.
- Écriture :
  - un fichier texte est enregistré avec son encodage et ses fins de ligne,
    de façon atomique, et seulement sur la version lue (`file_changed`
    sinon) ;
  - un envoi fait au plus 4 Gio, sans dépendance de plus (le corps brut de la
    requête). Il est écrit dans `cache/uploads`, sans verrou, puis déplacé en
    place une fois complet. Les envois interrompus sont supprimés au
    démarrage ;
  - un fichier existant n'est remplacé que sur demande ;
  - renommer ne déplace pas : le nom change, le dossier reste ;
  - supprimer est confirmé en répétant le nom (en le tapant, pour un dossier).
    Un dossier est supprimé sans jamais entrer dans un lien ou une jonction :
    seul le lien est retiré.
- Toujours protégés, à la racine du serveur : `server.jar`, `eula.txt`
  (l'EULA n'est acceptée que par l'utilisateur, dans MineControl) et
  `server.properties` (formulaire ci-dessus).

### Serveur en marche

- Choix validé : les changements sont permis et pris en compte au prochain
  démarrage, et l'interface le dit.
- Exceptions :
  - les mondes restent en lecture seule tant que le serveur n'est pas arrêté
    (`world_in_use`). Ce sont le dossier `level-name`, ses variantes
    `_nether` et `_the_end`, et tout dossier qui contient un `level.dat` ;
  - `server.properties` ne se modifie pas pendant le démarrage : Minecraft le
    réécrit à ce moment-là (`server_starting`).
- Un fichier ouvert par le serveur ou un autre programme donne une erreur
  claire (`server_files_in_use`) ; un téléchargement le vérifie avant
  d'envoyer quoi que ce soit.

### Une opération à la fois

- Chaque écriture prend le verrou des sauvegardes : rien n'est modifié pendant
  une sauvegarde, une restauration ou une installation, ni pendant que le
  serveur prépare son démarrage.
- Chaque changement est inscrit dans le journal des événements
  (`server.properties_updated`, `files.*`).

### API et interface

- `GET`, `PUT /api/v1/servers/{id}/properties`.
- `GET /api/v1/servers/{id}/files?path=` : liste d'un dossier.
- `GET …/files/content?path=`, `PUT …/files/content` : fichier texte.
- `GET …/files/download?path=` : téléchargement.
- `POST …/files/folders`, `POST …/files/rename`, `DELETE …/files?path=&confirm=`.
- `POST …/files/upload?folder=&name=&overwrite=` : envoi.
- Page serveur : sections « Réglages » (onglets par catégorie, « Autres »,
  « Gérés par MineControl ») et « Fichiers » (fil d'Ariane, liste, éditeur,
  envoi avec progression, confirmations).

## Options écartées

- **Toutes les clés en texte** : plus simple, mais rien n'empêche une valeur
  invalide, que Minecraft remplacerait en silence par sa valeur par défaut.
- **Une liste de clés par version** : difficile à tenir à jour ; les clés
  présentes dans le fichier suffisent.
- **Gestionnaire en lecture seule** : il aurait fallu ouvrir le dossier hors
  de MineControl pour le moindre changement de plugin.
- **Tout refuser pendant que le serveur tourne** : plus sûr, mais il faudrait
  l'arrêter pour préparer un changement. Seuls les mondes, réellement écrits
  par le serveur, sont protégés.
- **Envoi en `multipart/form-data`** : demande une dépendance de plus
  (`python-multipart`) pour un seul fichier à la fois.
- **Déplacer des fichiers entre dossiers** : renommer suffit pour l'instant.

## Conséquences

- Un changement fait pendant que le serveur tourne n'est pris en compte qu'au
  redémarrage. Certains plugins réécrivent leur configuration en s'arrêtant
  et peuvent effacer un changement fait entre-temps.
- Un fichier verrouillé au milieu de la suppression d'un dossier peut laisser
  cette suppression partielle ; MineControl le signale.
- Activer RCON reste possible, avec un avertissement : MineControl ne
  l'active jamais lui-même.
