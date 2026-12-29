# 0082 - Un quartier du hub par catégorie de jeux

- **Complète** : [ADR 0053](0053-mini-jeux.md) (le hub) et [ADR 0062](0062-jeux-pvp.md) (les catégories de la boussole)
- **Disposition remplacée par** : [ADR 0085](0085-grande-place-du-hub.md)

## Contexte

Les portails se plaçaient dans l'ordre d'ajout des jeux : le Jump à côté de Murder, le Dropper loin du Jump,
Hanako à l'opposé du Loup-garou. Avec dix-sept jeux, on ne savait plus où chercher, et il ne restait plus de place.

## Décision

- **Cinq quartiers**, un par catégorie de la boussole. L'Élimination entoure la place, le PvP reste à l'ouest autour de sa cour,
  le Mystère est au nord derrière le bassin aux cristaux, les Parcours sont au sud autour de l'étang, et la Création à l'est, près de
  la maison de thé.
- **Une entrée par quartier** : un torii avec son nom et ses bannières de couleur, au bout d'un chemin qui part de la place.
- **Le quartier Mystère est plus sombre** : arbres pâles et flammes bleues. L'île s'agrandit au nord, et un peu à l'est et au sud.
- **Des places libres sont déjà dessinées**, au moins une par quartier et dix en tout. En attendant un jeu, ce sont des petits jardins avec
  deux bancs.
- **Un nouveau jeu prend la première place libre de sa catégorie**, sans déplacer les autres. La liste des places est dans `hub.py`. S'il n'y en a
  plus, la construction s'arrête et le dit.
- **La boussole mène aux quartiers** : un clic sur le nom d'une catégorie y emmène. Cela ne marche que depuis le hub, car ce serait
  sinon une sortie que le jeu en cours ne verrait pas.
- **Une ligne de la boussole accepte six jeux** au lieu de cinq.

## Conséquences

- La carte passe à la version 26 : la mise à jour d'un serveur redessine le hub. Les arènes, les records et les profils ne changent pas.
- L'îlot de l'observatoire a changé de place. La mise à jour efface ce qui restait de l'ancien sous le niveau du sol.
- Le Dé à coudre a maintenant un portail comme les autres, et le Dropper garde son puits, au bord de l'étang.
