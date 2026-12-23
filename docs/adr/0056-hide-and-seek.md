# 0056 - Hide and Seek

## Contexte

Hide and Seek est le quatrième mini-jeu ([ADR 0053](0053-mini-jeux.md)) : des
joueurs se changent en objets d'un village, d'autres les cherchent. Les plugins
installés ne savent pas déguiser un joueur. Un plugin de plus serait à suivre à
chaque version de Minecraft, alors que les commandes du jeu suffisent.

## Décision

Comme pour le Jump ([ADR 0055](0055-jump.md)), BattleArena garde l'entrée,
l'attente, le compte à rebours et la sortie. Notre datapack porte les règles,
écrites par `tools/minigames/hide.py`.

- **Rôles** : un chercheur pour environ cinq joueurs, tiré au sort (2 dès
  8 joueurs, 3 dès 13, 4 dès 18). Personne ne commence deux fois comme chercheur
  avant que les autres aient eu leur tour.
- **Cachette** : 30 secondes pour choisir un des 18 objets et se placer. Les
  chercheurs attendent dans une pièce fermée.
- **Recherche** : 5 minutes. Un clic droit avec la lanterne fouille l'objet visé,
  une fois toutes les 1,5 seconde. Un joueur trouvé devient chercheur.
- **Indices** : un joueur caché choisit un son parmi neuf avec sa clochette, au
  plus un toutes les 3 secondes. Les chercheurs l'entendent de tout le village, avec sa
  direction ; les autres joueurs, seulement de près.
  Un joueur silencieux miaule tout seul : après 75 secondes, toutes les
  25 secondes, puis toutes les 10 secondes pendant la dernière minute.
- **Fin** : tous les joueurs sont trouvés, ou le temps est écoulé et les cachés
  gagnent. Si le dernier chercheur part, un autre est tiré au sort.
- **Seul** : le village et les déguisements se visitent sans chercheur. Une vraie
  partie commence dès qu'un autre joueur entre.
- **Retardataires** : l'arène reste ouverte pendant la partie. Qui arrive en
  retard cherche avec les autres et ne marque pas de point.

### Déguisement

Un joueur caché est invisible et l'objet choisi le suit. Après une seconde sans
bouger, sur un sol plein et dans une case libre, il devient un vrai bloc, avec la
même lumière que les autres. La case retrouve son contenu quand le joueur bouge,
est trouvé, quitte la partie ou perd la connexion.

Rien d'autre ne doit le trahir :

- son nom, son armure et ses objets en main ne se voient pas. Le masque, la
  clochette et le lit ont pour cela leur propre modèle dans le pack de textures ;
- un chercheur ne peut pas frapper : le bruit du coup révélerait un joueur
  invisible ;
- la lanterne entoure tous les objets du village, vrais ou faux ;
- l'affichage des boîtes de collision (F3+B) ne montre rien.

### Village

`tools/minigames/village.py` dessine un village au crépuscule, comme le hub. Des
lumières invisibles complètent les lanternes. La construction s'arrête si un
endroit accessible est trop sombre ou sort de la zone, si une maison est fermée
ou si un objet n'a pas assez d'exemplaires pour servir de cachette.

### Scores

Les joueurs jamais trouvés sont tous premiers. Si tout le monde est trouvé, les
chercheurs du départ sont premiers, suivis du dernier trouvé. Les points sont
ceux des autres jeux : 3, 2 et 1, rien pour le dernier. Une visite ne compte pas.

### Mise à jour

La carte change, donc le hub et les arènes sont redessinés. Les records du Jump
restent : `COURSE`, dans `build.py`, indique la carte qui a changé son parcours
pour la dernière fois.

## Limites

- Le pack de textures change : il doit être publié sur `main` avant la mise à jour
  d'un serveur.
- Les règles ont été vérifiées sur un vrai serveur avec des robots, jusqu'à
  20 joueurs. L'équilibre et le confort restent à valider en jeu.
