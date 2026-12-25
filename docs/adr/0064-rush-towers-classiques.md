# 0064 - Rush et The Towers comme sur les grands serveurs

## Contexte

Les jeux de PvP ([ADR 0062](0062-jeux-pvp.md)) s'écartaient de ce que les joueurs connaissent. Rush
était un BedWars rapide, The Towers une bataille entre deux châteaux, et le pont de Hikabrain passait
par une grande plateforme. Un bloc posé près d'un lit restait aussi jusqu'à une seconde avant de
disparaître. L'utilisateur veut les vraies règles, comme sur Funcraft, avec des cartes au style du hub.

Règles relevées sur : le [tutoriel HikaBrain de Funcraft](https://funcraft.nixuge.me/forum/threads/tutoriel-hikabrain-funcraft.40202/),
le [wiki HistoriaMC](https://www.historiamc.fr/fr/wiki/nos-jeux/hikabrain),
un [Rush publié sur GitHub](https://github.com/Fkmaxe/Rush-Minecraft),
une [présentation du Rush](https://www.bananatic.com/fr/jeux/minecraft-292/mg-pr-sentation-4-rush-12098)
et [The Towers 2020](https://maniacobra.com/the-towers-2020/). Aucune carte n'est copiée.

## Décision

### Hikabrain

- Le pont est une ligne droite d'un seul bloc de large. Un bloc lumineux marque son milieu.
- Dessous, il est plein jusqu'au vide, comme sur les cartes d'origine : un mur de grès qu'on creuse mais sous
  lequel on ne passe pas. Il est refait à chaque point.
- Deux murs ferment le couloir sur les côtés. Un bloc posé derrière eux ne tient pas : on ne les contourne pas.
- Épée en fer tranchant I, pioche, 64 pommes dorées et six piles de grès à chaque retour.

### Combat des cinq jeux de PvP

- Le recul est celui de la 1.8 : un coup en courant pousse plus fort (0,9 au lieu de 0,7) et un joueur
  touché en l'air est de nouveau soulevé, quelle que soit l'arme.
- L'attaquant reçoit 0,4 de recul en plus. La victime porte un objet invisible, dans l'emplacement de l'armure
  des chevaux, dont l'enchantement la soulève. Les deux partent en quittant le jeu.
- Les épées et les haches touchent à 0,2 bloc autour du corps (0,1 en 1.8). Après un clic dans le vide, le jeu
  du joueur ignore ses clics pendant une demi-seconde, et aucun serveur ne peut l'empêcher : on rate donc
  moins souvent.
- Comme en 1.8, une victime ne prend qu'un coup par demi-seconde, quel que soit le nombre de clics.

### Zones interdites

- Un bloc posé où rien ne doit tenir disparaît au tick suivant (un vingtième de seconde) et revient dans
  l'inventaire. Cela vaut pour les cinq jeux : lits, départs, marchands, forges et limite de hauteur.
- Le passage de chaque seconde reste, pour ce qu'une explosion ou deux joueurs au même instant
  laisseraient. Il attend que le bloc ait été rendu.

### Rush

- **Seule la TNT détruit un lit.** Elle se pose comme un bloc, s'allume au briquet et allume ses
  voisines. Celui qui l'a allumée est crédité. Son propre lit ne risque rien.
- Quatre marchands : bâtisseur, artificier, tavernier et armurier.
- Une mort fait perdre tous les achats. On repart en cuir, avec une pioche et 20 grès, sans épée.
- Bronze, fer et or à la forge, or au milieu, diamants sur deux îlots dès 3 minutes.
- Retour après 5 secondes. Les lits partent à 20 minutes, la partie finit à 30 au plus tard.
- La TNT allumée n'agit que dans un jeu de PvP : ailleurs, elle est retirée.

### The Towers et Shiro

- Le jeu des châteaux garde ses règles, ses temps et son numéro. Il s'appelle désormais **Shiro**
  (« château » en japonais).
- **The Towers** est un nouveau jeu : deux bases au-dessus du vide sur trois niveaux, un bassin au fond de
  chacune et trois pagodes au milieu. Aucun pont ne les relie : il reste 20 blocs de vide à franchir de
  chaque côté, que les joueurs comblent eux-mêmes. Un plongeon vaut un point, il en faut 10.
- Pas de marchand : quatre coffres par base, remplis toutes les 3 minutes, deux établis et une table
  d'enchantement. Les pagodes donnent fer, lapis, expérience, or et diamants.
- Une mort fait tout perdre, sauf une tenue en cuir et 32 blocs de verre, de quoi faire un pont.
- Un bassin se ferme 5 secondes après un point.
- Quatorze recettes sont apprises en entrant et oubliées en sortant : ailleurs, on ne fabrique
  toujours rien. Un objet fabriqué porte les mêmes marques que les autres, sinon il ne casserait rien.
  Pas de hache : sans attente entre deux coups, elle battrait l'épée.

## Conséquences

- Il y a quatorze jeux. Le nouveau a sa petite tour dans le hub, à côté de la cour des duels, et trois
  salles.
- Dans le plugin d'arènes, « Towers » désigne toujours Shiro. The Towers y porte le nom « LesTours » :
  changer l'ancien aurait touché les serveurs existants. Les joueurs passent par la boussole.
- Le pack de textures pèse 104 Ko : la limite promise passe de 100 à 120 Ko.
- La carte se redessine au premier démarrage après la mise à jour.
- L'équilibre du nouveau Rush et de The Towers reste à juger avec de vrais joueurs.
