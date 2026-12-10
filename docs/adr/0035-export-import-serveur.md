# 0035 – Exporter et importer un serveur

- **Statut** : acceptée, implémentée (phase 28) — 2026-12-10
- **Précise** : [ADR 0018](0018-sauvegardes.md) (sauvegardes et restauration,
  réutilisées)
- **Conception** : [export et import](../superpowers/specs/2026-12-10-export-import-serveur-design.md)

## Contexte

L'utilisateur veut changer de PC sans perdre ses serveurs, sans aller
chercher le dossier caché `%LOCALAPPDATA%\MineControl`. Le même fichier
permet de donner un serveur à quelqu'un qui utilise MineControl.

## Approches considérées

- **S'appuyer sur les sauvegardes** (choisie) : l'export fait une sauvegarde
  fraîche (déjà capable de copier un serveur en marche), l'import la remet
  en place avec la restauration existante.
- **Copier les dossiers directement** : écartée, il faudrait refaire la copie
  d'un serveur en marche et les vérifications des sauvegardes.
- **Tout déménager d'un coup** : écarté par l'utilisateur, un fichier par
  serveur.

## Décision

### Le fichier (`services/server_package.py`)

- `<nom>-<AAAA-MM-JJ>.minecontrol.zip`, nom valide sous Windows.
- `minecontrol-export.json` : format `1`, version de MineControl, réglages
  du serveur (ceux de la base : logiciel, version, loader, mémoire, port,
  fiabilité, sauvegardes automatiques…), métadonnées et sha256 de chaque
  sauvegarde, `current_backup` (la sauvegarde fraîche).
- `backups/<id>.zip` stockés sans recompression, `stats.json` (photos des
  statistiques), `catalog.json` (plugins, datapacks, modpack d'origine),
  `modpack.mrpack` pour un serveur modpack (le pack à donner aux joueurs).
- À la lecture, seuls ces noms sont acceptés : aucun `..`, lecteur ou chemin
  absolu ne peut être extrait. Format inconnu : `export_file_too_new` ;
  fichier illisible : `export_file_invalid`.

### Export (`services/server_export.py`)

- Une sauvegarde manuelle « Export du JJ/MM/AAAA » (serveur arrêté, ou lancé
  et prêt), puis le fichier dans `cache/exports/`. Une opération par
  serveur, refus pendant une sauvegarde ou une restauration.
- Fichier supprimé après 24 h et au lancement suivant.

### Import (`services/server_import.py`)

- L'envoi est écrit dans `cache/uploads/` ; pas de plafond fixe, la place
  libre est vérifiée (deux fois la taille du fichier) puis au fil de l'eau.
- Tout est vérifié avant de créer le serveur : le manifeste, les lignes du
  catalogue et des statistiques, et le sha256 de chaque sauvegarde, copiée
  dans `cache/imports/<import>/` (`backup_corrupted` sinon).
- Ensuite : création comme un nouveau serveur (même loader ; pour Paper, le
  build stable actuel de la même version), installation, sauvegardes rangées
  avec de nouveaux identifiants, restauration de la sauvegarde fraîche,
  lignes de statistiques et du catalogue.
- Ajustements signalés : nom pris → « Nom (2) » ; port pris → port libre
  suivant (jusqu'à +100) ; mémoire au-delà de celle du PC → ramenée.
- Jamais repris : le CLUF (`eula.txt` supprimé, à accepter comme pour un
  serveur neuf), « Ouvert aux amis », « Démarrer avec MineControl », le
  secret de la console de gestion (régénéré au démarrage).
- Un échec ne laisse rien : serveur, dossier, sauvegardes et pack supprimés.

### Interface

- Page du serveur : « Exporter » (arrêté ou en marche), avancement, puis
  « Télécharger le fichier ».
- Liste des serveurs : « Importer un serveur » à côté de « Nouveau
  serveur » : envoi, phases, ajustements, puis « Ouvrir le serveur ».

## Conséquences

- Essai réel entre deux dossiers de données isolés (serveur Vanilla 1.21.4
  créé pour l'occasion, jamais lancé) : export, téléchargement, import ;
  monde, réglages et sauvegardes identiques, pas de `eula.txt`, démarrage
  refusé tant que le CLUF n'est pas accepté.
- Pas d'essai d'export d'un vrai serveur lancé (il aurait fallu accepter le
  CLUF) : le chemin est celui des sauvegardes à chaud, déjà vérifié.
- Le journal des événements et l'historique de la console ne suivent pas.
