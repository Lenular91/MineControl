# 0108 - Des fenêtres faites de morceaux dessinés

- **Modifie** : [ADR 0107](0107-des-menus-sans-limite.md) (l'accueil)
- **État** : prototype, sur deux fenêtres seulement (l'accueil et BedWars). Les autres gardent leur fond d'avant jusqu'à la validation en jeu.

## Contexte

- Chaque fenêtre était une image entière, dessinée par des lignes de code : des aplats et des bordures simples, un fond par jeu.
- Une image de 256 pixels au plus est affichée par lettre de police. Une fenêtre de 176 pixels ne pouvait donc pas être plus fine que l'interface du jeu.
- Une couleur par jeu, des icônes de huit pixels et des noms sur deux lignes serrées : rien ne se ressemblait vraiment.

## Décision

- **Une fenêtre est un assemblage** : un fond commun, un bandeau illustré, des cadres, des icônes et des lettres, chacun posé à sa place (`rendu/pieces.py`,
  `rendu/tableaux.py`). Un nouveau jeu n'apporte que son bandeau.
- **Les images ont deux points par pixel de l'interface**. Elles restent nettes aux échelles 2, 4 et 6 du jeu. Les textes courants suivent la grille de l'interface.
- **Les illustrations sont des fichiers** (`tools/minigames/images/`), plus du code : elles peuvent venir d'un dessinateur ou d'un autre outil.
- **Un alphabet plus étroit** : le nom d'un jeu tient sur une ligne à côté de son objet. Un nom trop long a un nom court, le nom entier reste dans l'infobulle.
- **L'accueil** montre six jeux : ceux où quelqu'un attend, ceux qui se jouent, puis des jeux à découvrir. Les favoris (18 au plus) et les derniers jeux (12) ont leur
  propre page. Un bouton montre les joueurs connectés quand il y en a. « Retour » n'y est plus : on y revient, on n'en part pas.

## Comment

- Le titre ne contient que des clés de traduction (`<lang_or:h.accueil.0:''/>`). Le fichier de langue du pack dit quelles lettres les composent. **Sans le pack, elles ne
  disent rien** et un titre simple est lu.
- Ce qui change d'un joueur à l'autre est un morceau de la clé : `h.nom1.%zmenu_argument_d1%` devient `h.nom1.bedwars`. Toutes les valeurs possibles sont écrites par
  la construction.
- Les objets restent ceux du jeu. Ils portent le numéro 7001 : le pack rend alors la vitre grise invisible, et les icônes un peu plus petites. Sans le pack, la fenêtre a des
  vitres et des objets ordinaires, avec leurs textes et leurs clics.
- `tools/dev/fenetre.py` dessine une fenêtre construite sans ouvrir le jeu, à l'échelle voulue, avec ou sans le pack.
- `tools/dev/objets.py` relit les modèles des icônes dans le jeu, à refaire quand la version du jeu change ou qu'un jeu a une nouvelle icône.

## Conséquences

- Le pack passe de 2,96 à 3,05 Mo. Un bandeau pèse environ 12 Ko : 3,35 Mo pour 25 jeux, 3,7 pour 50, 4,3 pour 100. La limite de 3,5 Mo sera à relever vers 35 jeux.
- À l'échelle 3, une image à deux points par pixel est un peu moins régulière. Rien ne déborde.
- Chaque fenêtre a neuf pixels de plus que celles du jeu, au-dessus : le jeu laisse toujours cette place.
