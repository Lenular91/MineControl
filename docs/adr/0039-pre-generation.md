# 0039 – Pré-génération du monde

- **Statut** : acceptée, implémentée (phase 32) — 2026-12-10
- **Précise** : [ADR 0038](0038-serveur-optimise.md) (mods installés par le
  job d'installation)
- **Conception** : [pré-génération](../superpowers/specs/2026-12-10-pre-generation-design.md)

## Contexte

Quand des joueurs explorent un monde neuf, le serveur génère les chunks à la
volée : c'est la principale cause de ralentissement. L'utilisateur veut que
ses amis arrivent dans un monde déjà prêt, sans que la création du serveur
prenne plus d'une grosse minute.

## Approches considérées

- **A. Tout générer à la création** : écartée, une zone de 2 000 blocs
  demande un quart d'heure ou plus.
- **B. Courte préparation à la création, puis génération automatique quand
  le serveur est vide, en pause dès qu'un joueur arrive** (choisie) : la
  création reste rapide et le monde se complète sans gêner personne.
- **C. Génération seulement à la demande** : écartée, il faudrait y penser
  et attendre devant l'écran.

## Décision

### Chunky

- Le mod ou plugin [Chunky](https://modrinth.com/plugin/chunky) (Modrinth
  `fALzjamp`, SHA-512, Fabric API en dépendance sur Fabric) fait la
  génération. Il existe pour Fabric, NeoForge, Forge et Paper : un Vanilla
  pur n'a pas de pré-génération (un Vanilla optimisé, sur Fabric, en a une).
- MineControl ne lui envoie que des commandes qu'il construit lui-même
  (`chunky spawn`, `chunky radius N`, `chunky start`, `chunky pause`,
  `chunky continue`), par `Lifecycle.send_internal`.
- Progression lue dans la console : `Task running|finished for <monde>.
  Processed: N chunks (P%)`. Chunky formate les nombres selon la langue du
  système : « 4,48% » et « 63 001 » en français sont acceptés (constaté sur
  un vrai serveur). Minecraft 26.x les précède de « System chat: », accepté
  aussi.
- Tant que Chunky n'est pas installé, la page demande à Modrinth s'il existe
  pour la version du serveur (`released`) : sinon le bouton est grisé avec
  l'explication, et l'activation répond `chunky_not_released` (422).

### Données (migration `0018`)

Table `world_pregens`, une ligne par serveur : zone (rayon en blocs, 1 000,
2 000 par défaut, 3 000 ou 5 000), chunks traités, pourcentage, état
(`waiting`, `running`, `paused_players`, `paused_user`, `done`), tâche déjà
lancée ou non. Supprimée avec le serveur.

### À la création

- Case « Pré-générer le monde (recommandé) », cochée, sauf Vanilla pur et
  modpacks. Chunky est installé par le job d'installation ; un échec ne
  bloque jamais la création (avertissement `pregen.chunky_failed`).
- Si le CLUF a été accepté **par l'utilisateur** et que le Java du serveur
  est installé : phase « Préparation du monde » — le serveur démarre, génère
  pendant 45 s au plus, Chunky est mis en pause, le serveur s'arrête
  proprement. Bouton « Passer » (`POST …/install/skip-world`). Un échec est
  un avertissement (`pregen.prepare_failed`), le serveur reste installé.
- Sans CLUF accepté, rien ne démarre : la génération viendra au premier
  lancement.

### Ensuite (`PregenController`)

Toutes les 5 s, pour chaque serveur en marche : vide (nombre de joueurs
connu et nul) → génération, joueur connecté ou nombre inconnu → `chunky
pause`. Après une pause pour des joueurs, la reprise attend 1 minute sans
joueur. La pause manuelle désactive la reprise automatique jusqu'à
« Reprendre ». Changer la zone relance la génération sur la nouvelle zone.
Fin : événement INFO « monde pré-généré jusqu'à N blocs ».

### Page du serveur

Carte « Pré-génération du monde » : zone, place disque estimée, progression,
état, Pause / Reprendre, « Activer la pré-génération » (installe Chunky,
serveur arrêté). Routes `GET|PUT /servers/{id}/pregen`,
`POST …/pregen/pause|resume`.

## Essai réel (Vanilla optimisé 1.21.4, dossier isolé)

- Préparation à la création : 70 s en tout (démarrage, 45 s de génération,
  arrêt), environ 2 800 chunks, 4,5 % d'une zone de 2 000 blocs.
- Relancé vide : reprise automatique là où Chunky s'était arrêté, environ
  60 à 75 chunks par seconde.
- Pause et reprise manuelles vérifiées dans la console de Chunky.
- Place disque : 97 Mo de `region/` pour environ 7 700 chunks, soit environ
  12,5 Ko par chunk. L'estimation compte 12 Kio par chunk (≈ 0,7 Go pour
  2 000 blocs).

## Conséquences

- Le CLUF n'est jamais accepté d'office : la préparation à la création n'a
  lieu que si l'utilisateur l'a coché.
- Les arrêts restent gracieux, y compris après la préparation.
- Un joueur qui arrive n'attend jamais la génération : elle s'arrête dès
  qu'il est compté.
