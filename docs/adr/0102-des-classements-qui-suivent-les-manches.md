# 0102 - Des classements qui suivent les manches

- **Complète** : [ADR 0054](0054-panneau-soiree.md), [ADR 0075](0075-discord-webhook.md), [ADR 0095](0095-records-et-classement-general.md)

## Contexte

- La page Soirée se rafraîchit toutes les deux secondes chez chaque personne qui la regarde. Chaque fois, MineControl relisait toutes les manches depuis la première
  et refaisait toutes les additions.
- La fin d'une manche et le démarrage du serveur refaisaient le même travail, plusieurs fois, pour le hub, les titres et les profils.
- Avec dix mille manches, un rafraîchissement prenait un quart de seconde, et 3,6 secondes à huit personnes.
- Chaque message pour le jeu créait son propre fil d'exécution. Deux manches finies ensemble envoyaient deux fois les classements, sans ordre garanti.

## Décision

- **Les manches de la base restent la seule vérité.** Rien d'autre n'est écrit : ni total enregistré, ni migration. Un total enregistré pourrait se tromper sans que
  personne ne le voie.
- **MineControl garde les totaux en mémoire** (`minigames_scores.py`), une seule fois par serveur pour tous ceux qui regardent, et ne lit que les manches arrivées
  depuis le dernier passage.
- **Il vérifie qu'il ne s'est pas trompé.** À chaque nouvelle manche, et sinon au plus une fois par minute, le nombre de manches, la dernière d'entre elles et sa
  date doivent être ceux attendus. Au moindre écart, ou après une erreur, tout est relu depuis la première manche.
- **« Nouvelle soirée »** ne relit que les manches de la soirée.
- **Un seul fil parle au jeu.** Il prend les demandes à la suite, sans doublon, et s'arrête quand il n'y en a plus.
- **Discord ne relit que la soirée à publier**, de la manche la plus récente jusqu'à la pause qui la précède.
- **À égalité de points, l'ordre est fixe**, par nom. Il dépendait de l'ordre de lecture quand deux noms ne différaient que par les majuscules.

## Ce qui n'a pas changé

- Les règles de calcul, l'adresse et le contenu des réponses, la page elle-même. Aucune manche, aucun record, profil ou succès n'est touché.
- L'ancien et le nouveau code ont répondu exactement la même chose sur des historiques de 1 000, 10 000 et 50 000 manches : la page, les commandes du hub et les
  profils de 60 joueurs.

## Mesures

Vraie application sous Windows, manches simulées de deux à huit joueurs, même ordinateur avant et après. Les temps sont des médianes.

| Manches | Rafraîchir, une personne | Rafraîchir, huit personnes à la fois | Fin d'une manche | Démarrage du serveur |
|---|---|---|---|---|
| 100 | 6,7 → 5,0 ms | 78 → 46 ms | 5,2 → 3,1 ms | 37 → 36 ms |
| 1 000 | 20 → 4,9 ms | 385 → 45 ms | 39 → 3,4 ms | 74 → 59 ms |
| 10 000 | 253 → 5,0 ms | 3 624 → 46 ms | 356 → 4,6 ms | 608 → 255 ms |
| 50 000 | 1 455 → 5,2 ms | 17 050 → 45 ms | 2 336 → 14 ms | 4 028 → 1 192 ms |

- « Fin d'une manche » va jusqu'aux messages prêts pour le hub, « démarrage » est le temps pour préparer tous les messages envoyés au jeu.
- Dix manches finies ensemble : un fil et deux messages, au lieu de dix et dix.
- Avec 50 000 manches, l'application occupe environ 150 Mo au lieu de 300.

## Conséquences

- **Le premier regard après le lancement de MineControl lit encore tout** : environ 0,5 seconde pour 10 000 manches et 1,4 pour 50 000. C'est voulu : après un
  redémarrage, une mise à jour ou une base restaurée, les totaux repartent toujours des manches.
- Des manches retirées de la base par un autre programme, ou une dernière manche dont la date a changé, sont remarquées en une minute au plus. Des points
  retouchés sans changer ni le nombre de manches ni la dernière date ne le sont qu'au prochain lancement. MineControl ne fait jamais rien de tout cela lui-même.
- Les classements sont dans la base de MineControl, pas dans le monde Minecraft. Restaurer la sauvegarde d'un serveur ne les change donc pas, comme avant.
