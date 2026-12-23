# 0058 - Murder

## Contexte

Murder est le cinquième mini-jeu ([ADR 0053](0053-mini-jeux.md)) : un tueur se
cache parmi les joueurs, un détective le cherche et les autres survivent. Comme
pour Hide and Seek ([ADR 0056](0056-hide-and-seek.md)), les commandes de Minecraft
suffisent, sans plugin de plus. Le tir ne doit pas demander de charger l'arc.

## Décision

BattleArena garde l'entrée, l'attente, le compte à rebours et la sortie. Notre
datapack porte les règles, écrites par `tools/minigames/murder.py`.

- **Rôles** : un tueur et un détective tirés au sort, les autres sont innocents.
  Chacun ne lit que le sien. Personne n'a deux fois le même de ces deux rôles avant
  que les autres aient eu leur tour.
- **Départ** : les armes arrivent 10 secondes après le tirage.
- **Tueur** : son couteau frappe de près, ou se lance une fois toutes les 6 secondes.
- **Détective** : son arc tire au premier clic, puis se recharge en 5 secondes.
  À sa mort ou à son départ, l'arc reste au sol pour un innocent.
- **Lingots** : dix lingots donnent un arc avec une flèche. Le tueur peut en
  ramasser pour se cacher parmi les autres, mais n'a pas d'arc.
- **Mort** : un seul coup suffit. Qui abat un innocent meurt aussi.
- **Fin** : le tueur est seul, le tueur est mort ou parti, ou les 5 minutes sont
  passées et les innocents gagnent. Tout le monde brille pendant la dernière minute.
- **Visite** : à moins de 4 joueurs, personne ne meurt et l'auberge se découvre. Une
  partie commence dès que le quatrième entre.
- **Retardataires** : ils suivent la partie en spectateurs, comme les joueurs
  éliminés et ceux qui regardent. Les murs cacheraient tout depuis un balcon.

### Armes

L'arc de Minecraft doit se charger. Le couteau et l'arc sont donc des cornes de
chèvre avec un autre dessin : le jeu compte leur clic droit aussitôt et affiche
lui-même la pause. Un enchantement du datapack signale le clic gauche du couteau.

Les plugins bloquent tous les dégâts. Le datapack suit lui-même la trajectoire de
la flèche et du couteau, s'arrête aux murs et cherche un joueur touché.

Rien ne trahit un rôle : les noms sont cachés, car ils se liraient à travers les
murs, et la mort ne s'annonce pas à tout le monde. Le corps reste au sol, avec
l'apparence du joueur.

### Auberge

`tools/minigames/ryokan.py` dessine deux étages autour d'une cour : 18 pièces, une
galerie, des bains, un jardin et un tunnel. Deux fausses bibliothèques se
traversent et des placards cachent des échelles. La construction s'arrête si une
pièce n'a pas deux sorties, si un coin est sombre ou si un passage est inaccessible.

### Scores

Si les innocents gagnent, ceux qui sont en vie sont tous premiers et le tueur est
dernier. S'il gagne, il est premier, suivi du dernier éliminé. Les points sont ceux
des autres jeux : 3, 2 et 1, rien pour le dernier. Une visite ne compte pas.

### Mise à jour

La carte change, donc le hub et les arènes sont redessinés. Les records du Jump
restent. Le pack de textures des joueurs ne change pas.

## Limites

- Une arme tenue en main se voit, comme dans tout Murder : le tueur doit ranger son
  couteau.
- Les règles ont été vérifiées sur un vrai serveur avec des robots, jusqu'à
  20 joueurs. L'équilibre et le confort restent à valider en jeu.
