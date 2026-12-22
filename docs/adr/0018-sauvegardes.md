# 0018 – Sauvegardes

- **Statut** : acceptée, implémentée (phase 11) — 2026-12-05
- **Précise** : [ADR 0003](0003-dossier-de-donnees.md) (dossier `backups/`)
  et [ADR 0015](0015-console-temps-reel.md) (commandes envoyées par
  MineControl)

## Contexte

Les spécifications (P1) demandent des sauvegardes manuelles et automatiques,
et la restauration des mondes. La phase 11 devait trancher :

- comment sauvegarder un serveur en marche sans copier un monde à moitié
  écrit ;
- ce que contient une sauvegarde ;
- comment fonctionnent les sauvegardes automatiques et combien en garder ;
- comment restaurer sans risquer de perdre le dossier actuel.

## Décision

### Contenu : le dossier du serveur, sans ce qui se recrée

- Une sauvegarde est une archive `.zip` (ouvrable par Windows) dans
  `backups/<serveur>/<id>.zip`. Choix validé.
- Elle contient tout le dossier du serveur : mondes, `server.properties`,
  listes des joueurs, plugins et leurs réglages. Elle ne contient pas
  `server.jar`, `logs/` ni les caches des jars (`cache/`, `libraries/`,
  `versions/`), qui se retéléchargent ou se recréent, ni les `session.lock`.
- Les liens et jonctions ne sont jamais suivis : une sauvegarde ne contient
  que des fichiers vraiment situés dans le dossier du serveur.
- Les fichiers déjà compressés (régions `.mca`, `.dat`…) sont stockés tels
  quels ; les autres sont compressés.
- L'archive contient une fiche `minecontrol-backup.json` (serveur, version,
  type, date) ; sa taille, son nombre de fichiers et son sha256 sont gardés
  dans la table `backups`.
- L'archive est écrite à côté de son nom final, puis renommée. La ligne de
  `backups` n'est ajoutée qu'une fois l'archive complète. Une archive
  interrompue (`.partial`) est supprimée au démarrage suivant.
- L'espace disque libre est vérifié avant de commencer.

### Serveur arrêté ou en marche

- **Arrêté** : copie directe.
- **En marche** (lancé par MineControl et prêt), choix validé :
  1. `save-off` : le serveur n'écrit plus ses mondes ;
  2. `save-all flush` : il écrit tout maintenant et attend le disque ;
  3. MineControl attend que le serveur confirme (`Saved the game`, ou
     `Saved the world` et `Save complete.` dans les anciennes versions), 120 s
     au plus. Seule une ligne écrite par le serveur compte, pas un joueur
     qui l'écrit dans le chat ;
  4. copie des fichiers ;
  5. `save-on`, toujours, même en cas d'échec.
- `flush` existe depuis la 1.7 et les versions plus anciennes l'ignorent.
- **Exception, Paper avant 1.13** : sur Paper 1.8.8, `save-all flush` ne se
  termine jamais et le serveur finit arrêté par sa propre surveillance.
  MineControl envoie `save-all` seul, puis attend que les fichiers de région
  ne changent plus pendant 2 s. Constaté sur la 1.8.8, appliqué par prudence
  aux versions 1.9 à 1.12, non vérifiées.
- Si le serveur s'arrête ou redémarre pendant la copie, la sauvegarde échoue :
  il a enregistré ses mondes entre-temps, et l'archive pourrait mélanger
  anciens et nouveaux fichiers.
- Refusé : un serveur en démarrage ou en arrêt, et un orphelin, car
  MineControl n'a plus sa console.

### Une opération à la fois

- Une seule sauvegarde ou restauration à la fois par serveur, faite en
  arrière-plan. La progression est gardée en mémoire et l'interface la suit.
- Pendant l'opération, le serveur ne peut être ni démarré, ni modifié, ni
  supprimé : le démarrage et la sauvegarde prennent le même verrou, ils ne
  peuvent donc jamais se chevaucher. L'arrêt reste toujours possible.
- Supprimer un serveur supprime aussi ses sauvegardes.

### Sauvegardes automatiques

- Réglage par serveur (table `backup_schedules`), choix validé : toutes les
  1, 6, 12 ou 24 h, et le nombre de sauvegardes automatiques à garder (1 à
  50, 7 par défaut).
- Chaque minute, un serveur est sauvegardé si sa dernière sauvegarde, de
  n'importe quel type, est plus ancienne que l'intervalle, **et** s'il a
  tourné depuis. Un serveur arrêté reçoit donc une dernière sauvegarde, pas
  une par jour.
- Un serveur en démarrage, en arrêt ou orphelin attend la minute suivante.
  Après un échec, l'essai suivant attend 1 h (ou l'intervalle, s'il est plus
  court).
- Après chaque sauvegarde automatique, seules les plus récentes sont gardées.
  Les sauvegardes manuelles et celles faites avant une restauration ne sont
  jamais supprimées automatiquement.

### Restauration

- Seulement serveur arrêté, et confirmée en tapant le nom du serveur. La
  sauvegarde doit venir de la même version de Minecraft.
- Avant tout changement, l'archive est vérifiée :
  - son sha256 doit correspondre à celui de la base ;
  - chaque nom de fichier est contrôlé : ni `..`, ni chemin absolu, ni lecteur,
    ni flux NTFS, ni nom réservé de Windows.
- Le dossier actuel est d'abord sauvegardé (type « avant restauration »).
- La sauvegarde est extraite à côté du dossier (`servers/.restore-…`), puis
  les dossiers sont échangés par renommages. `server.jar`, `logs/` et les
  caches du serveur actuel sont gardés. Si un renommage échoue, l'ancien
  dossier est remis en place.
- Les réglages gérés par MineControl (port, motd…) sont réécrits dans
  `server.properties`. L'EULA n'est jamais acceptée par une restauration :
  `eula.txt` n'est réécrit que si l'utilisateur l'a acceptée dans
  MineControl.

### API et interface

- `GET /api/v1/servers/{id}/backups` : sauvegardes, opération en cours et
  réglage automatique.
- `POST /api/v1/servers/{id}/backups` : sauvegarde, avec un libellé
  facultatif.
- `GET …/backups/{backup}/download` : l'archive.
- `POST …/backups/{backup}/restore?confirm={nom}` : restauration.
- `DELETE …/backups/{backup}?confirm={id}` : suppression.
- `PUT …/backups/schedule` : réglage automatique.
- Section « Sauvegardes » de la page serveur :
  - liste, téléchargement, restauration et suppression confirmées ;
  - progression de l'opération ;
  - erreurs expliquées en français ;
  - réglage automatique.

## Options écartées

- **Sauvegarder serveur arrêté seulement** : plus simple, mais il faudrait
  arrêter le serveur pour chaque sauvegarde, et les sauvegardes automatiques
  ne pourraient pas tourner pendant le jeu.
- **Mondes seulement** : plus petit, mais les réglages, les listes des
  joueurs et les plugins seraient perdus.
- **Sauvegarde avant chaque démarrage** : rien pendant une longue session de
  jeu.
- **`.tar.gz`** : Windows ne l'ouvre pas aussi facilement qu'un `.zip`.
- **Copie de fichiers sans archive** : plus rapide à restaurer, mais des
  milliers de petits fichiers, sans empreinte unique pour vérifier la copie.
- **Garder les sauvegardes d'un serveur supprimé** : il faudrait pouvoir les
  restaurer dans un autre serveur ; écarté pour l'instant.

## Conséquences

- Une sauvegarde d'un serveur en marche suspend l'enregistrement automatique
  du monde pendant la copie. Un arrêt brutal de la machine pendant ce temps
  perdrait ce qui n'était pas encore enregistré.
- Les sauvegardes automatiques ne tournent que lorsque MineControl est ouvert.
- Les sauvegardes « avant restauration » s'accumulent : c'est l'utilisateur
  qui les supprime.
- Une sauvegarde ne se restaure que dans le serveur qui l'a faite, et pour la
  même version de Minecraft.
