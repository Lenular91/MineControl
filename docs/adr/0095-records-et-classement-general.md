# 0095 - Auteur des records et classement général

- **Complète** : [ADR 0054](0054-panneau-soiree.md), [ADR 0055](0055-jump.md), [ADR 0069](0069-choix-de-la-carte.md)

## Contexte

- Les fenêtres des cartes donnaient le record du serveur sans dire à qui il était. Le nom n'était écrit que sur le panneau du départ.
- Le classement général existait déjà dans la pagode du hub, mais pas dans MineControl. Remettre la soirée à zéro donnait l'impression de
  tout perdre.

## Décision

**Records**

- **Le jeu garde le nom avec le temps**, dans un stockage du monde : `minijeux:records`, `{jump: {nom: "Bob", temps: 1853}}`, en vingtièmes de
  seconde.
- **Les records déjà faits gardent leur auteur** : son nom est lu sur le panneau du départ, où il était déjà écrit.
- **On le voit** dans la fenêtre de chaque carte, sur le panneau et dans l'onglet Soirée. Le hub est prévenu quand un record tombe.
- **MineControl le demande au jeu** au démarrage et à la fin de chaque course, avec `data get storage`, puis garde la réponse
  (`servers.race_records`, migration `0032`). Les records restent donc lisibles serveur éteint. La réponse donne toujours tous les
  records : un nouveau monde les vide aussi dans MineControl.
- La ligne lue doit correspondre en entier. Un message du chat commence par le nom de son auteur et ne peut pas l'imiter.

**Classements**

- **Deux classements côte à côte** : la soirée et le général, qui compte toutes les manches depuis la première.
- **« Nouvelle soirée » ne remet à zéro que la soirée.** Aucune manche n'est jamais supprimée : les points d'avant cette version sont
  déjà dans le général.

## Conséquences

- Une nouvelle course apparaît d'elle-même dans la liste : le fichier `minigames.zip` donne les parcours qui ont un record.
- Un record battu pendant que MineControl est fermé est repris au démarrage suivant du serveur, puisque c'est le jeu qui le garde.
- Un joueur est reconnu par son pseudo. S'il en change, son record garde l'ancien.
