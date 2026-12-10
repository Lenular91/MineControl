# Exporter et importer un serveur (phase 28) — conception

- **Date** : 2026-12-10

## Intention

L'utilisateur veut changer de PC sans perdre ses serveurs. Sur l'ancien PC, il
exporte un serveur dans un fichier. Sur le nouveau, il l'importe dans
MineControl, et le serveur revient tel qu'il était, sans toucher au dossier
caché `%LOCALAPPDATA%\MineControl`. Le même fichier permet aussi de donner un
serveur à quelqu'un d'autre qui utilise MineControl.

## Objectifs

- **Un fichier par serveur**, choisi un par un (choix de l'utilisateur).
- **Contenu du fichier** (choix de l'utilisateur : avec les sauvegardes et
  l'historique) :
  - l'état actuel du serveur : mondes, réglages, joueurs, plugins, mods,
    datapacks ;
  - toutes ses sauvegardes ;
  - l'historique des statistiques des joueurs ;
  - ses réglages gardés dans la base de MineControl.
- **Export** depuis la page du serveur, même s'il tourne : avancement visible,
  puis téléchargement du fichier.
- **Import** depuis la liste des serveurs : choix du fichier, vérification,
  création du serveur, avancement visible, puis acceptation du CLUF avant le
  premier démarrage.

## Non-objectifs

- Tout déménager d'un coup (approche B, écartée par l'utilisateur).
- Emporter le journal des événements et l'historique de la console.
- Importer autre chose qu'un fichier exporté par MineControl (un monde solo,
  un dossier de serveur venu d'ailleurs).
- Fusionner un fichier dans un serveur existant : un import crée toujours un
  nouveau serveur.

## Anti-objectifs

- Accepter le CLUF Minecraft à la place de la personne qui importe.
- Écrire quoi que ce soit hors des dossiers de MineControl, quel que soit le
  contenu du fichier (noms dangereux, liens, archive piégée).
- Un serveur importé à moitié : un import qui échoue ne laisse rien derrière
  lui.
- Exporter un serveur dans un état incohérent (monde en cours d'écriture).

## Approches

- **1. S'appuyer sur les sauvegardes** (choisie par l'utilisateur) : l'export
  fait une sauvegarde fraîche (déjà capable de copier un serveur en marche),
  puis réunit dans un `.zip` toutes les sauvegardes, les réglages et
  l'historique. L'import restaure la sauvegarde fraîche avec le mécanisme de
  restauration existant, déjà vérifié.
- **2. Copier les dossiers directement** : écartée, il faudrait réécrire la
  copie d'un serveur en marche et les vérifications des sauvegardes.

## Conception

### Le fichier exporté

- Un `.zip` nommé `<nom du serveur>-<date>.minecontrol.zip`.
- Contenu :
  - `minecontrol-export.json` : format, version de MineControl, date, et les
    réglages du serveur (nom, logiciel, version Minecraft, build Paper,
    version du loader, Java demandé, mémoire, joueurs max, mode de jeu,
    difficulté, MOTD, profil Java, relance après plantage, redémarrage
    quotidien, démarrage avec MineControl, sauvegardes automatiques) ;
  - `backups/<id>.zip` : chaque sauvegarde telle quelle, avec ses
    métadonnées et son sha256 dans le manifeste ; la plus récente est la
    sauvegarde fraîche, marquée comme état actuel ;
  - `stats.json` : les photos des statistiques (déjà compressées) ;
  - `catalog.json` : les plugins, mods et datapacks installés depuis un
    catalogue, et le modpack d'origine, pour garder leurs mises à jour.
- Les archives sont stockées sans être recompressées.

### Export

- Une tâche de fond par serveur, avec avancement :
  1. sauvegarde fraîche (type « export », serveur lancé ou non) ;
  2. assemblage du fichier dans le cache de MineControl ;
  3. téléchargement par le navigateur (ou la fenêtre de l'application).
- La sauvegarde fraîche reste dans les sauvegardes du serveur.
- Le fichier assemblé est supprimé après 24 h ou au lancement suivant.
- Place libre vérifiée avant de commencer.

### Import

- Le fichier est envoyé par le navigateur, comme un envoi de fichier
  existant. Limite : la place libre, pas de plafond fixe de 4 Go.
- Vérifications avant de créer quoi que ce soit :
  - manifeste lisible et format connu (un fichier d'une version plus récente
    de MineControl est refusé avec un message clair) ;
  - réglages validés comme une création de serveur ;
  - chaque nom de l'archive vérifié (pas de `..`, de lecteur, de lien) ;
  - sha256 de chaque sauvegarde ;
  - place libre pour tout extraire.
- Ensuite, en tâche de fond avec avancement :
  1. création du serveur avec ses réglages ;
  2. installation du programme du serveur et de Java, comme une création ;
  3. restauration de la sauvegarde fraîche dans son dossier ;
  4. rangement des sauvegardes, de l'historique et des installations du
     catalogue.
- En cas d'échec, le serveur et ses fichiers sont supprimés.
- Le CLUF n'est jamais repris du fichier : `eula.txt` est remis à `false`, et
  l'acceptation est demandée comme pour un serveur neuf.

### Conflits sur le nouveau PC (choix de Claude, à corriger si besoin)

- Nom déjà pris : « Survie (2) », « Survie (3) »…
- Port déjà pris : le port libre suivant, écrit aussi dans
  `server.properties`.
- Mémoire plus grande que ce que ce PC permet : ramenée au maximum autorisé,
  et signalé.
- « Ouvert aux amis » repart décoché (la box peut être différente) ; idem pour
  « démarrer avec MineControl », pour ne pas lancer un serveur dès l'import.
- Le secret de la console de gestion (MSMP) est régénéré.

### Interface

- Page du serveur : un bouton « Exporter » (menu des actions), avec
  l'avancement puis « Télécharger le fichier ».
- Liste des serveurs : un bouton « Importer un serveur » à côté de
  « Nouveau serveur » : choix du fichier, envoi avec avancement, puis
  résumé de ce qui a été ajusté (nom, port, mémoire).
- États : chargement, erreur expliquée en français, succès.

## Laissé au constructeur

- Le format exact du manifeste et la version de format.
- Où ranger l'avancement des tâches (comme les sauvegardes).
- Le nom exact des codes d'erreur.
