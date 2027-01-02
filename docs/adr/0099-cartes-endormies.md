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

Si cette liste est illisible, MineControl ne devine pas : les parties ne donnent pas de points, l'onglet Soirée le dit, et une nouvelle lecture est tentée toutes
les dix secondes. Une partie commencée avant la lecture n'est pas comptée, car il lui manquerait des résultats.

## Mesures

Même serveur d'essai sous Windows, de 1 à 2 Go de mémoire, avant (révision 47) et après (révision 48). La mémoire vivante est celle qui reste après un
nettoyage complet.

| Situation | Mesure | Avant | Après |
|---|---|---|---|
| Serveur vide | Morceaux de cartes chargés | 11 478 | 0 |
| Serveur vide | Mémoire vivante | 1 234 Mo | 519 Mo |
| Serveur vide | Mémoire du processus | 1 834 Mo | 1 437 Mo |
| Serveur vide | Processeur | 1,00 % | 0,61 % |
| Serveur vide | Tick moyen, P95, P99 | 2,4 / 7,8 / 9,1 ms | 1,1 / 6,3 / 6,9 ms |
| Deux joueurs au Jump | Morceaux de cartes chargés | 11 982 | 700 |
| Deux joueurs au Jump | Mémoire vivante | 1 292 Mo | 565 Mo |
| Deux joueurs au Jump | Tick moyen, P95, P99 | 2,6 / 9,5 / 14,9 ms | 1,2 / 7,9 / 8,2 ms |

- Du clic à l'arrivée dans une carte endormie, sur les 59 arènes : 0,76 seconde au milieu, 1,2 seconde au plus.
- Un réveil ne dépasse pas 15 ms dans un tick. Le premier après un démarrage peut atteindre 40 à 60 ms, une seule fois.
- Après 236 réveils de suite, la mémoire du processus n'a pas grandi, et la mémoire vivante revient à 544 Mo.
- Les cartes redessinées en entier sont identiques à celles de la version précédente, avec 1 620 morceaux chargés au plus à la fois.

## Conséquences

- L'entrée dans une carte endormie prend moins d'une seconde dans la plupart des cas.
- Ajouter une carte ne coûte plus rien au repos : le module reçoit son numéro, son nom et sa zone, et s'occupe du reste.
- Un code qui agit sur une arène hors d'une partie doit d'abord la réveiller, ou attendre son prochain réveil.
- Aucun record, classement, profil ou succès n'est touché, et les joueurs n'ont rien à télécharger.
- Revenir à une version précédente se fait avec une sauvegarde du serveur, qui remet aussi les morceaux que cette version gardait chargés. Avec les seuls
  fichiers de `minigames-previous`, il faut en plus redessiner les cartes : `scoreboard players set #carte mj_n 0` dans la console, puis un redémarrage.
- Les numéros des arènes vont jusqu'à 99, car 100 et plus désignent leurs balcons. Il y en a 59.
  L'[ADR 0101](0101-des-arenes-par-centaines.md) lève cette limite.

## Mise à jour du 2 janvier 2027

Le réveil en avance ne se fait plus qu'à la porte d'un jeu, au hub : celui qui s'y tient va jouer. La boussole ouvre maintenant la fenêtre de chaque jeu
([ADR 0107](0107-des-menus-sans-limite.md)), et feuilleter les 25 aurait réveillé une vingtaine de cartes pour rien. Depuis la boussole, la carte se réveille au moment de jouer.
