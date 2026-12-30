# 0096 - Six pistes de bateau et classement général sur la place

- **Complète** : [ADR 0080](0080-course-de-bateaux.md), [ADR 0069](0069-choix-de-la-carte.md), [ADR 0054](0054-panneau-soiree.md),
  [ADR 0095](0095-records-et-classement-general.md)

## Contexte

- La course de bateaux n'avait qu'une piste, le Jardin de glace. Ses règles étaient écrites pour une seule course à la fois.
- Le classement général existait dans le hub, mais au deuxième étage de la pagode : les joueurs ne voyaient que celui de la soirée.

## Décision

**Cinq nouvelles pistes**, choisies au portail comme celles du Jump et du Dropper :

| Piste | Ce qu'on y trouve |
|---|---|
| Mont Fuji | la neige en plein jour, un lac gelé, une grotte sous la montagne, un château de glace |
| Nuit des lanternes | une ville en fête, plus de cent échoppes, des ponts sur un canal, un feu d'artifice |
| Cratère de l'oni | la lave au bord de la glace, des falaises, un démon dont on traverse la bouche |
| Palais sous la mer | des coraux, un abîme, les côtes d'une baleine en tunnel, le palais du roi dragon |
| Voie lactée | une route arc-en-ciel entre les étoiles, sans bordure hors des virages |

- **Un outil commun** (`pistes.py`) trace chaque piste à partir d'une ligne de points : glace, bordures, portes, départ. La construction
  s'arrête si la glace est barrée, si une porte est de travers ou s'il manque une bordure ailleurs qu'au-dessus d'une chute.
- **Toutes les pistes sont plates** : un bateau ne monte pas et perd sa vitesse en l'air.
- **Chaque piste a ses propres compteurs**, son record et son ciel. Plusieurs courses peuvent avoir lieu en même temps. Ce qui ne dépend pas de la
  piste (monter en bateau, retirer les bateaux vides) n'est écrit qu'une fois.
- **Une piste n'est chargée que si quelqu'un y est.** Seule la place du départ le reste, pour la barrière et le panneau du record. C'est déjà le
  cas des cartes d'élytres ; le Jardin de glace suit la même règle.
- **La glace simple devient plus claire** dans le pack de textures : celle du jeu cache les trois quarts de ce qui est dessous. Sans le pack,
  tout fonctionne, l'arc-en-ciel est seulement plus pâle.

**Classements du hub**

- **Un panneau à deux étages sur la grande place** : toutes les manches en haut, la soirée en bas. Côte à côte, il aurait caché un
  portail depuis le centre. La pagode garde son panneau et ses statues.

## Conséquences

- Le record du Jardin de glace et les meilleurs temps déjà faits sont gardés.
- La mise à jour redessine les cartes au premier démarrage. Les joueurs téléchargent un nouveau pack de textures.
- Pour garder la mémoire au même niveau, les boîtes de moins de 300 blocs passent des commandes aux structures, que le jeu oublie après la
  pose.
