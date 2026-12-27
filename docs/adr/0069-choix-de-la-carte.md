# 0069 - Plusieurs cartes pour un même mini-jeu

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0055](0055-jump.md), [ADR 0056](0056-hide-and-seek.md)
  et [ADR 0061](0061-dropper-de-a-coudre.md)

## Contexte

Le Dropper, le Jump et Hide and Seek n'avaient qu'une carte chacun. Ceux qui courent contre la montre
en font vite le tour. L'utilisateur voulait cinq autres niveaux de Dropper, difficiles et sans
ressemblance entre eux, et deux autres cartes pour le Jump et pour Hide and Seek, dont une sombre à
chaque fois, dans l'esprit de l'horreur japonaise.

| Jeu | Cartes |
|---|---|
| Dropper | Puits, Abysses, Festin, Forge, Cosmos, Manoir (six puits chacune) |
| Jump | Ascension, Falaise, Squelette |
| Hide and Seek | Village, Port, Maudit |

## Décision

- **Une carte est une arène de plus**, comme les salles du PvP (ADR 0063) : ses joueurs, son compte à
  rebours, ses règles. Plusieurs cartes d'un même jeu se jouent en même temps. L'application n'a rien
  à savoir de plus : elle les reçoit par la liste `rooms` du manifeste.
- **La carte se choisit dans une fenêtre**, ouverte par le portail et par la boussole. Une image par
  carte, une lanterne quand quelqu'un y est, le record et son propre temps. Un clic droit regarde.
  « Au hasard » choisit une carte libre.
- **Celui qui entre le premier l'annonce dans le chat**, avec un lien pour le rejoindre : sinon les
  joueurs se dispersent sans le savoir.
- **Une course en cours ne se rejoint pas.** Le joueur reçoit un lien pour regarder.
- **Chaque carte de Jump et de Dropper a ses temps et son record.** Les anciens temps sont gardés pour
  la première carte, qui n'a pas changé.
- **En soirée, tout le monde va sur la même carte**, tirée parmi celles qui sont libres, jamais deux
  fois de suite la même.
- **À Hide and Seek, tout ce qui sert aux règles porte le nom de la carte** (étiquettes, objets,
  réserve de blocs) : deux parties voisines ne se mélangent pas. Seule la liste de ceux qui ont déjà
  cherché est commune, pour que chacun ait son tour toute la soirée.
- **Chaque nouvelle carte a son ciel**, par un biome de la dimension des arènes.
- **Un palier du Jump compte d'un bord à l'autre.** La zone faisait 7 blocs sur un palier de 11 : en
  coupant par le bord intérieur, un joueur manquait l'étape et arrivait au sommet sans rien gagner.

## Conséquences

- Les dessins sont vérifiés à la construction : sauts possibles sans raccourci, puits où un joueur
  simulé atteint l'eau, places accessibles, lumière suffisante pour les cachettes.
- Des robots ont fini les cinq Dropper et les deux Jump, et joué deux parties de Hide and Seek à la
  fois, sur un serveur Paper 26.1.2. La difficulté reste à juger par de vrais joueurs.
- Neuf arènes de plus restent chargées. Leur dessin a imposé un autre changement,
  l'[ADR 0070](0070-cartes-en-structures.md).
