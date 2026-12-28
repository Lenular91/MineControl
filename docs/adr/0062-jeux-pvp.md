# 0062 - BedWars, Rush, The Towers et Hikabrain

> Règles de Rush et de Hikabrain modifiées par l'[ADR 0064](0064-rush-towers-classiques.md). Le jeu
> nommé ici The Towers s'appelle désormais Shiro ; The Towers est un autre jeu.

## Contexte

Ce sont les dixième à treizième mini-jeux ([ADR 0053](0053-mini-jeux.md)), et les premiers
où l'on se bat par équipes à l'épée. Des joueurs craignaient le combat des versions récentes.
L'utilisateur a choisi de retirer seulement l'attente entre deux coups d'épée, et de voir le
reste après de vraies parties. Comme pour les jeux précédents, aucun plugin de plus.

Avec treize jeux, une seule ligne dans la boussole du hub ne suffisait plus : elle est refaite
aussi.

## Décision

### Combat

- **Épée sans attente** : chaque coup frappe à pleine force, seulement dans ces quatre jeux.
  La valeur normale revient en sortant.
- **Pas de coup circulaire** : sans attente, chaque coup toucherait aussi tous les voisins.
- **Soin lent** : un demi-cœur toutes les 4 secondes, et jamais faim. Le soin normal des
  versions récentes est si rapide qu'un combat ne finirait pas.
- Le dernier joueur à t'avoir touché depuis moins de 10 secondes est crédité de ta chute.
- Les coéquipiers ne se blessent pas. Revenir en jeu donne 3 secondes de protection.

### Équipes, seul ou en coop

- Un objet de la salle d'attente permet de choisir son équipe, et le tirage complète. Une équipe
  ne prend jamais plus de la moitié des joueurs. Les amis qui ont choisi la même restent ensemble.
- **Seul, ou tous dans la même équipe**, c'est un défi contre la montre : casser les trois lits
  (BedWars) ou celui d'en face (Rush), plonger trois fois (The Towers), toucher le lit d'en face
  (Hikabrain). Les meilleurs temps seul et en coop sont séparés. Un défi ne rapporte rien pour la
  soirée.
- Un ami qui arrive pendant un entraînement lance une vraie partie, après 10 secondes pour choisir
  son équipe.
- Un retardataire renforce la plus petite équipe parmi celles qui ont encore leur lit. Au BedWars,
  il reçoit une île libre pendant les 3 premières minutes. Après une coupure, chacun retrouve son
  équipe.
- **Scores de la soirée** : 3 points à chaque joueur de l'équipe gagnante. Au BedWars, les équipes
  suivantes ont 2 puis 1 point, et la première éliminée aucun.

### Règles

| | BedWars | Rush | The Towers | Hikabrain |
|---|---|---|---|---|
| Équipes | 2 à 4 | 2 | 2 | 2 |
| Carte | Archipel | Rivages | Donjons | Passerelle |
| Pour gagner | rester la dernière équipe | rester la dernière équipe | 10 plongeons dans le bassin d'en face | toucher 5 fois le lit d'en face |
| Retour après une mort | 5 s, tant que le lit tient | 3 s, tant que le lit tient | 3 s | aussitôt |
| Monnaies | fer, or, diamant, émeraude | bronze, fer, or | fer, or, diamant | aucune |
| Lits retirés | à 18 min | à 10 min | | |
| Fin | à 23 min | à 14 min | à 20 min | à 12 min |

Au BedWars, au Rush et à Shiro, la forge a autant de tas de fer et d'or que **le mode a de joueurs par équipe** (décembre 2026) : un en 1v1,
quatre en 4v4. Chacun est aussi rapide que pour un joueur seul, et assez loin des autres pour ne pas prendre celui d'un
ami. Avant, une équipe de quatre se partageait un seul tas, 2,5 fois plus rapide. Toutes les bases en ont autant, même une
équipe incomplète : compter les joueurs présents aurait laissé un joueur seul loin derrière celui qui ramasse les quatre
tas de son équipe. Il n'y en a jamais plus de cinq. À l'entraînement, ce sont les joueurs présents qui comptent, pour que
les meilleurs temps ne dépendent pas de la salle. L'émeraude de la forge améliorée tombe au milieu.

The Towers n'a pas de forge : ses coffres et ses pagodes donnaient autant à quatre joueurs qu'à un seul. Ils donnent
maintenant une part pour deux joueurs par équipe, trois parts au plus, toujours selon le mode et non les présents.

À la fin du temps, les deux jeux de lits donnent la victoire à l'équipe qui a le plus de joueurs en
vie, puis le plus d'éliminations. Dans les deux autres, l'équipe en tête gagne ; à égalité, le
prochain point décide.

### Blocs et explosions

- Les joueurs restent en mode aventure. Chaque objet dit lui-même ce qu'il peut casser et où il se
  pose : les joueurs ne cassent donc jamais la carte, et une main vide ne casse rien.
- Les cartes n'utilisent jamais un bloc que les joueurs peuvent poser, sauf le pont de Hikabrain,
  fait pour être cassé et redessiné après chaque point. Sinon, la construction s'arrête.
- La TNT s'allume dès qu'on la pose. Les explosions épargnent la carte, le verre et l'obsidienne, et
  ne blessent que les adversaires.
- Avant chaque partie, les blocs posés sont retirés, quelques couches à la fois.

### Boutique

- Un clic n'est qu'un souhait : le serveur vérifie la distance du marchand, le prix et ce que le
  joueur possède déjà, puis donne l'objet.
- Chaque joueur a son propre déclencheur. Avant, si deux coéquipiers cliquaient sur le même marchand au
  même instant, un seul avait la boutique.
- La fenêtre ne se rouvre que si son contenu change, et zMenu accepte un clic toutes les 80 ms au lieu
  de 250. Avant, la moitié des achats rapides étaient perdus.

### Boussole et fenêtres

- Les treize jeux tiennent en cinq lignes : PvP, Élimination, Parcours, Mystère et Création. Chacun
  montre ses règles et ses joueurs. Clic gauche pour jouer, clic droit pour regarder.
- `/jeux` ouvre aussi la boussole, et `/hub` ramène au hub.
- Toutes les fenêtres ont leur décor, envoyé avec le pack de textures comme les lettres d'une police.
  Pour zMenu, ce sont des coffres ordinaires.
- L'application range les jeux de la même façon, à la création et dans l'onglet « Soirée ». Le numéro
  de chaque jeu, écrit dans la console, ne change pas : les anciens scores restent justes.

### Cartes et hub

- Un côté est dessiné une fois, puis tourné pour les autres équipes : les chances sont égales.
- Chaque carte a son ciel, sa lumière et la couleur de ses feuilles, grâce à un biome posé sur elle.
- Dans le hub, la « cour des duels » réunit les quatre portails autour de deux combattants.

## Conséquences

- Le pack de textures passe de 11 à 76 Ko. Il doit être sur `main` avant la mise à jour d'un serveur.
- La carte est redessinée au premier démarrage après la mise à jour. Les records du Jump et du
  Dropper sont gardés.
- Des robots ont joué des parties complètes sur un vrai serveur, jusqu'à 20 joueurs. Un tick y
  prenait de 3 à 10 ms, sur 50 disponibles. Les deux défauts de la boutique viennent de ces essais.
- Le ressenti du combat, les prix et la durée des parties restent à valider avec de vrais joueurs. Les
  réglages communs sont au début de `tools/minigames/duels.py`.
- **Défauts relevés à la livraison**, corrigés par l'[ADR 0063](0063-salles-et-tailles.md) :
  - sans attente entre deux coups, la hache de BedWars frappe plus fort que les épées ;
  - un joueur peut fabriquer de petits objets dans son inventaire ;
  - un clic droit éteint une vigne lumineuse, et la remise en état ne la rallume pas. Le hub a
    le même défaut ;
  - la boussole et l'application annoncent Hide and Seek dès 1 joueur, alors que seul on ne fait que
    visiter ;
  - elles annoncent aussi les quatre jeux de PvP dès 1 joueur. Ils doivent être annoncés dès 2 (1v1,
    2v2 ou plus) : seul, ce n'est qu'un entraînement.
