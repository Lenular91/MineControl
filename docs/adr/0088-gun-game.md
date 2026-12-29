# 0088 - Gun Game

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0062](0062-jeux-pvp.md)

## Contexte

- Les jeux PvP se jouaient tous en équipes, avec une base à défendre ou une boutique. Il manquait un combat immédiat, chacun pour soi.
- Dix armes différentes doivent rester lisibles : on change d'arme plusieurs fois par minute.

## Décision

- **Dix armes dans un ordre fixe**, du fusil à mèche au simple éventail. Chaque élimination donne la suivante. La première élimination
  avec l'éventail gagne la partie.
- **Quatre armes de corps à corps parmi les dix.** Mourir d'une de ces armes fait perdre un rang : s'approcher est risqué, mais rapporte double.
- **Les combats de la 1.8**, comme dans les autres jeux PvP : pas de temps de recharge, même recul.
- **Une seule arme en main**, rien à ramasser. Le nom de l'arme et la façon de s'en servir s'affichent à chaque changement.
- **On revient loin des autres** : le jeu choisit la place la plus éloignée du joueur le plus proche.
- **Une carte sur deux niveaux**, le Quartier des forges. Quatre passerelles relient les étages en anneau. On ne peut ni en sortir ni tomber
  dans le vide, et la construction s'arrête si une place de départ est coupée des autres.
- **Seul, c'est une course contre la montre** : un mannequin de paille par arme. L'arrivée d'un ami lance une vraie partie.

## Conséquences

- Le fusil à mèche, le kunaï et l'éventail ont leur propre dessin dans le pack de textures.
- Le moteur des duels accepte maintenant un jeu sans équipes.
- L'arme tirée au clic droit ne lance aucun projectile : la balle est calculée tout de suite, sans retard pour celui qui tire.
