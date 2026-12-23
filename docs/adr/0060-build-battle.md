# 0060 - Build Battle

## Contexte

Build Battle est le septième mini-jeu ([ADR 0053](0053-mini-jeux.md)) : tout le monde
construit sur le même thème, puis chacun note les autres. Les joueurs passent en
mode créatif, qui permet de tout casser et de tout faire apparaître : il faut donc
protéger le reste de l'arène. Comme pour les jeux précédents, aucun plugin de plus.

Avec sept jeux, leur liste prenait aussi trop de place : en haut de l'écran du hub,
sur la page de création et dans les README.

## Décision

BattleArena garde l'entrée, l'attente, le compte à rebours et la sortie, et
n'autorise à construire que pendant la partie. Notre datapack porte les règles,
écrites par `tools/minigames/batir.py` :

1. **Thème** (8 s) : tiré au hasard. Aucun ne revient avant tous les autres.
2. **Construction** (5 min) : chacun sur sa parcelle, en créatif.
3. **Visite** : pour chaque construction, 15 s pour noter de 1 à 5 avec les objets de
   la barre, puis 4 s pour découvrir l'auteur. Le vote se termine en 2 s dès que tout
   le monde a noté.
4. **Podium** : la moyenne décide, les ex æquo partagent leur place.

- **Sans note** : le joueur compte pour « Bien » (3 sur 5) : s'abstenir ne
  pénalise pas une construction.
- **Départ d'un joueur** : sa parcelle est sautée. La partie s'arrête s'il ne reste
  qu'une personne.
- **Atelier libre** : à moins de 3 joueurs, on construit sans thème ni note. La partie
  commence au troisième, sur des parcelles neuves.
- **Retardataires** : ils suivent la partie en spectateurs.

### Protection de l'arène

- Un joueur reste à moins de 3 blocs de sa parcelle et ne peut pas atteindre celle du
  voisin.
- Les allées sont comparées à une copie cachée sous le jardin et réparées si besoin,
  un morceau à la fois.
- Hors du temps de construction, la portée des joueurs est nulle : ils volent sans
  pouvoir toucher un bloc.
- Les objets qui font sortir ou qui explosent malgré les règles sont retirés, comme
  les monstres. Les animaux calmes restent, immobiles.
- Les parcelles sont nettoyées au début de la partie suivante, en 2 secondes.

### Liste des jeux

- En haut de l'écran, le hub ne nomme que les jeux où quelqu'un joue.
- À la création, chaque jeu tient sur une ligne ; un clic montre ses règles.
- Dans les README, quatre petites cartes par rangée, sans texte dans l'image. Les
  règles sont dans une liste repliée.

### Mise à jour

La carte change, donc le hub et les arènes sont redessinés. Les records du Jump
restent. Le pack de textures ne change pas.

## Limites

- Le jeu ne juge pas ce qui est construit.
- Les règles ont été vérifiées sur un vrai serveur avec des robots, jusqu'à
  20 joueurs (2 ms de calcul par cycle en moyenne). À 20, la visite dure plus de
  6 minutes. Les durées et le confort restent à valider en jeu.
