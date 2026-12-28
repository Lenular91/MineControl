# 0078 - Le hub et la carte Fallen Kingdom protégés de tous, opérateurs compris

- **Complète** : [ADR 0067](0067-carte-fk-hanami.md) et [ADR 0073](0073-menu-du-fondateur.md)

## Contexte

- Au hub des mini-jeux, un opérateur pouvait frapper les autres joueurs. Le plugin du hub interdit bien les
  coups, sauf à qui a la permission `akropolis.player.pvp`, donc à tous les opérateurs.
- En créatif, une épée tue un personnage du hub, même invulnérable : Minecraft laisse passer les coups d'un
  joueur en créatif.
- Dans un Fallen Kingdom, le plugin laisse tout casser et tout poser tant que la partie n'est pas lancée.

## Décision

### Au hub

- `permissions.yml` retire `akropolis.player.pvp` à tout le monde, comme il retirait déjà la casse, la pose et
  l'usage des blocs.
- Les personnages ont l'effet Résistance, au niveau qui annule tous les dégâts : c'est la seule chose qui arrête un coup en
  créatif.

### Dans un Fallen Kingdom

- **Avant la partie, MineControl met les joueurs en mode aventure** : ils visitent sans rien casser. Cela vaut à leur
  arrivée, à l'arrêt d'une partie et quand on coche la case, même pour un joueur en créatif.
- **Le maître du jeu garde son mode** : c'est lui qui pose les coffres et corrige la carte.
- **Au lancement, tout redevient normal.** Le plugin passe lui-même en survie ceux qui ont une équipe. Après le
  compte à rebours, MineControl le fait pour les autres, puis pour chaque retardataire.
- **Dans le doute, rien.** Pendant le compte à rebours ou une pause, ou si la sauvegarde du plugin est illisible,
  aucun mode n'est changé.
- **Une case dans Carte**, cochée au départ (migration `0031`). Elle vaut pour toutes les cartes.

## Conséquences

- Un opérateur qui se remet lui-même en créatif garde ce mode jusqu'à sa prochaine arrivée : la protection évite
  l'accident, elle ne retire pas ses droits à un opérateur.
- Si MineControl est fermé, plus rien ne protège la carte, et un joueur sans équipe reste en mode aventure
  jusqu'à sa réouverture.
- « Reprendre la carte d'origine » reste le moyen de réparer une carte abîmée.
- Cette protection concerne le jeu. La copie de la carte ou du hub depuis le dépôt public est une autre question.
