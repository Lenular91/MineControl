# 0099 - Les cartes des mini-jeux dorment quand personne n'y joue

- **Complète** : [ADR 0053](0053-mini-jeux.md)

## Contexte

- Le serveur de mini-jeux gardait en permanence le départ de ses 59 arènes : environ 6 000 morceaux de monde demandés, et 11 500
  réellement en mémoire avec leurs voisins. Chaque carte ajoutée augmentait la mémoire et le travail du serveur, même sans joueur.
- L'objectif est d'aller vers cinquante jeux ou plus. La mémoire au repos ne doit donc plus dépendre du nombre de cartes.
- Charger une carte d'un seul coup arrête le jeu pendant 90 à 230 millisecondes. Tous les joueurs le sentent, même dans une autre partie.
- Une fonction de Minecraft ne trouve ni les blocs ni les entités d'une carte qui n'est pas chargée : une partie ne doit jamais commencer trop tôt.

## Décision

- **Au repos, seul le hub est chargé.** Chaque arène a trois états : endormie, en réveil, éveillée (`tools/minigames/veille.py`).
- **Un réveil étalé.** Le jeu lit lui-même, en arrière-plan, les morceaux autour de ceux qu'on lui demande. Une arène demande donc d'abord une grille
  clairsemée, un morceau sur vingt-cinq, puis le reste, déjà prêt. Trois demandes au plus par instant de jeu, et une seule arène à la fois.
- **Une seule porte d'entrée.** Personnages, fenêtres, boussole, groupes, soirée et rejouer passent tous par `veille/entre`. Le joueur lit
  « la carte s'ouvre dans un instant », puis il entre dès que l'arène est éveillée.
- **Un réveil en avance quand c'est possible** : à l'ouverture de la fenêtre d'un jeu à une seule carte, à l'ouverture de celle d'un duel pour la première
  salle libre, au choix de la carte, et dès l'annonce du prochain jeu d'une soirée.
- **Le sommeil après une minute seule**, sans partie, sans joueur ni spectateur, et sans personne en chemin ou qui veut rejouer. Une revanche retrouve
  donc toujours une carte déjà éveillée.
- **Un filet.** Qui tape la commande de l'arène n'attend pas : le reste de la carte est chargé d'un coup au plus tard au compte à rebours.
- **Les panneaux et personnages d'une arène se posent à son réveil**, une seule fois après une mise à jour.
- **Une remise à zéro à chaque démarrage.** Elle libère les morceaux que les anciennes versions gardaient, sans intervention. Les joueurs présents pendant
  un rechargement gardent leur arène.
- **Le dessin des cartes, arène par arène.** À la création du serveur et à la mise à jour, chaque arène est chargée, dessinée, puis libérée.

## Points attribués au bon jeu

MineControl retrouvait le jeu d'une partie avec les numéros de sa propre version. Sur un serveur pas encore mis à jour, ces numéros peuvent désigner un autre
jeu. Le serveur garde maintenant la liste de ses arènes dans `minecontrol.json`. Pour les serveurs plus anciens, MineControl la relit dans les arènes installées.

## Conséquences

- L'entrée dans une carte endormie prend moins d'une seconde dans la plupart des cas.
- Ajouter une carte ne coûte plus rien au repos : le module reçoit son numéro, son nom et sa zone, et s'occupe du reste.
- Un code qui agit sur une arène hors d'une partie doit d'abord la réveiller, ou attendre son prochain réveil.
- Aucun record, classement, profil ou succès n'est touché, et les joueurs n'ont rien à télécharger.
