# 0093 - L'imposteur

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0058](0058-murder.md)

## Contexte

- Ce jeu de tâches et de votes demande au moins quatre joueurs. Le groupe joue souvent à deux ou trois : il doit pouvoir découvrir le jeu sans attendre.
- Un joueur éliminé tôt s'ennuie, et un détail visible (un objet en main, un nom à travers un mur) suffit à trahir l'imposteur.

## Décision

- **Un palais japonais de dix salles autour d'un trône.** Une tâche par salle, chacun en reçoit cinq au hasard : bougies, perles à plonger, méditation, thé à
  porter sans courir, mannequins, mélodie. Quatre se font dans une fenêtre : recette, rouleaux, étoiles et calligraphie.
- **Un imposteur, deux à partir de huit joueurs.** Personne ne l'est deux fois avant que les autres l'aient été.
- **Il fait semblant.** Il a une liste de tâches, mais rien n'est compté : la barre ne bouge pas.
- **Sa lame et son masque sont invisibles pour les autres.** Le pack ne les dessine que dans l'inventaire et la main de leur propriétaire.
- **Une attente entre deux éliminations** : 25 secondes, et 20 au début ou après une réunion. Un mur arrête la lame.
- **Trois sabotages**, avec une attente commune : lanternes éteintes jusqu'au brasero rallumé, esprit à calmer avec deux gongs en 45 secondes, portes fermées
  8 secondes. Une porte ne se ferme jamais sur un joueur, et une réunion annule tout.
- **Les paravents dorés sont ses passages** : ils relient des salles par groupes. Pour les autres, ce sont de beaux paravents.
- **Un corps ou la cloche réunit tout le monde autour de la table.** On parle, puis on vote en regardant un joueur ou dans une liste. En cas d'égalité ou de
  vote blanc, personne ne sort.
- **Les éliminés finissent leurs tâches**, invisibles, et elles comptent. Ensuite, ils volent en spectateur.
- **À moins de quatre, une visite libre** : toutes les tâches et tous les passages s'essaient. La partie commence à l'arrivée du quatrième.

## Conséquences

- Les innocents gagnent par leurs tâches ou leurs votes. L'imposteur gagne quand ils ne sont plus assez nombreux, si l'esprit n'est pas calmé, ou après douze minutes.
- Le jeu accepte douze joueurs : une couleur de kimono et une place à table pour chacun.
- Des robots ont joué chaque tâche, chaque sabotage et chaque fin, à quatre, cinq et neuf.
- Le dessin des cartes avance avec un seul compteur. Avant, un serveur arrêté en plein dessin en lançait deux au redémarrage, et une grande carte pouvait rester vide.
