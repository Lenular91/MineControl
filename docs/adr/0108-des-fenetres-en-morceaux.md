# 0108 - Des fenêtres faites de morceaux dessinés

- **Modifie** : [ADR 0107](0107-des-menus-sans-limite.md) (l'accueil), [ADR 0079](0079-profil-et-succes.md) (les fenêtres du profil)
- **État** : implémentée pour toutes les fenêtres (branche `feat/refonte-menus`). La liste, la vérification en jeu et les illustrations à demander
  sont dans [MENUS-HANAMI](../MENUS-HANAMI.md).

## Contexte

- Chaque fenêtre était une image entière, dessinée par des lignes de code : des aplats et des bordures simples, un fond par jeu.
- Une image de 256 pixels au plus est affichée par lettre de police. Une fenêtre de 176 pixels ne pouvait donc pas être plus fine que l'interface du jeu.
- Le dessin et les clics étaient écrits à deux endroits : rien n'empêchait un bouton d'être à côté de son image.
- Une couleur par jeu, des icônes de huit pixels et des noms sur deux lignes serrées : rien ne se ressemblait vraiment.

## Décision

- **Une fenêtre est un assemblage** : un fond commun, un bandeau illustré, des cadres, des icônes et des lettres, chacun posé à sa place (`rendu/pieces.py`).
- **Un seul constructeur** (`Window`, `rendu/cadre.py`) : une place donne à la fois le dessin et la zone cliquable. La construction s'arrête si deux zones se
  touchent, si l'une sort de la fenêtre ou si un texte dépasse de son cadre.
- **Un nouveau jeu n'a rien à écrire** : ses fenêtres viennent de sa fiche. Ses images vont dans `jeux/<id>/images/` et sont toutes facultatives.
- **Les images ont deux points par pixel de l'interface**. Elles restent nettes aux échelles 2, 4 et 6 du jeu. Les textes courants suivent la grille de l'interface.
- **Les illustrations sont des fichiers**, plus du code : elles peuvent venir d'un dessinateur ou d'un autre outil.
- **Un alphabet plus étroit** : le nom d'un jeu tient sur une ligne à côté de son objet. Un nom trop long a un nom court, le nom entier reste dans l'infobulle.
- **L'accueil** montre six jeux : ceux où quelqu'un attend, ceux qui se jouent, puis des jeux à découvrir. Les favoris (18 au plus) et les derniers jeux (12) ont leur
  propre page. Un bouton montre les joueurs connectés quand il y en a. « Retour » n'y est plus : on y revient, on n'en part pas.
- **Le profil** s'ouvre sur un résumé, avec une page par catégorie et une page de tous les jeux.
- **Trois états partout pareils** : verrouillé (éteint, cadenas, progression quand elle se compte), débloqué (clair, coche), porté (cadre rose).

## Comment

- Le titre ne contient que des clés de traduction (`<lang_or:h.accueil.0:''/>`). Le fichier de langue du pack dit quelles lettres les composent. **Sans le pack, elles ne
  disent rien** et un titre simple est lu.
- Ce qui change d'un joueur à l'autre est un morceau de la clé : `h.nom1.%zmenu_argument_d1%` devient `h.nom1.bedwars`. Toutes les valeurs possibles sont écrites par
  la construction. Un nombre ou un pseudo est écrit tel quel, et compte ses chiffres pour rester aligné.
- Les objets restent ceux du jeu. Le numéro 7001 rend une icône un peu plus petite ; 7002 la rend invisible, car le bouton est déjà dessiné dessous. Tout autre
  numéro laisse l'objet du jeu tel quel : il peut venir d'un autre plugin. Sans le
  pack, on voit donc un objet ordinaire qui dit ce que fait le bouton : une flèche, une émeraude, un œil (`SIGNS`, `rendu/pieces.py`).
- `tools/dev/planche.py` dessine toutes les fenêtres sur une planche, depuis les sources, à l'échelle voulue, avec ou sans le pack.
- `tools/dev/objets.py` relit les modèles des icônes dans le jeu, à refaire quand la version du jeu change ou qu'un jeu a une nouvelle icône.

## Conséquences

- Les ordres des anciennes fenêtres gardent leur numéro. Ceux des nouvelles pages du profil (401, 700 à 702, 901 à 907, et 10001 à 14999 : mille numéros par catégorie) s'ajoutent à la suite. Scores, records, succès et
  récompenses portées ne changent pas de place.
- À l'échelle 3, une image à deux points par pixel est un peu moins régulière. Rien ne déborde.
- Chaque fenêtre a neuf pixels de plus que celles du jeu, au-dessus : le jeu laisse toujours cette place.
- Plusieurs jeux partagent une même scène dans d'autres couleurs, en attendant leur propre dessin.

## Mesures

Le même serveur d'essai, 20 robots, l'archive d'avant (révision 54) puis celle-ci, au second passage, quand Java est chaud :

| | Avant | Après | Après, 50 jeux d'essai |
|---|---|---|---|
| Tick moyen, 20 joueurs au hub | 2,0 ms | 2,1 ms | 2,0 ms |
| Les mêmes, 10 arènes éveillées | 2,4 ms | 2,6 ms | 2,6 ms |
| Les mêmes, 40 fenêtres ouvertes par seconde | 3,0 ms | 2,8 ms | 4,5 ms |
| Commandes pour ouvrir l'accueil | 780 | 241 | 241 |
| Mémoire du processus | 1 595 Mio | 1 549 Mio | 1 570 Mio |
| Lignes de fonctions | 74 439 | 75 108 | 80 763 |
| Pack de textures | 2,96 Mo | 3,44 Mo | 3,45 Mo, sans images propres |

Les écarts de moins d'une demi-milliseconde ne veulent rien dire : la même archive varie d'autant d'un passage à l'autre. À 50 jeux, un seul tick de
141 ms a relevé la moyenne des fenêtres ouvertes ; il n'est pas revenu au premier passage (3,5 ms).

## La taille du pack : moins de 5 Mo

- **Décidé le 2 janvier 2027 : « moins de 5 Mo »**, au lieu de 3,5 Mo, avec un avertissement à 4,5 Mo. À 10 Mbit/s, c'est quatre secondes au lieu de trois, une
  seule fois par version. La construction affiche le poids, avertit dès 4,5 Mo et s'arrête à 5 Mo sans rien écrire ; un test relit aussi le pack livré.
- Cette limite est la nôtre : Minecraft accepte 250 Mo. Le pack est aujourd'hui à 3,44 Mo.
- Les sons des jeux d'horreur pèsent 1,6 Mo, les fenêtres environ 0,55 Mo.
- Les images d'un jeu pèsent environ 11 Ko avec une carte, 30 Ko avec six. Un catalogue de 50 jeux irait donc vers 3,9 Mo, et 100 jeux vers 4,8 Mo, sans compter
  de nouveaux sons.

## Écarté

- **Une image entière par fenêtre** : 100 images de 352 x 444 points, à refaire pour chaque texte, et un nouveau jeu en demanderait au moins trois.
- **Des objets avec un modèle à nous** (`item-model`) : sans le pack, le jeu affiche un cube violet et noir. Un numéro sur un objet ordinaire laisse l'objet visible.
- **Réduire les illustrations à un point par pixel** : elles pèseraient trois fois moins, mais c'est ce que les fenêtres d'avant avaient de trop.
