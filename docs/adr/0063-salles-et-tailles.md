# 0063 - Tailles d'équipe, salles et personnages

## Contexte

Les quatre jeux de PvP ([ADR 0062](0062-jeux-pvp.md)) n'avaient qu'une arène chacun, et la taille
des équipes dépendait du nombre de joueurs. À 20, Hikabrain devenait un 10v10 sur une passerelle
étroite. L'utilisateur veut choisir, comme sur les grands serveurs : 1v1v1v1, 2v2, 3v3. Il
demande aussi plusieurs parties à la fois, la correction des défauts relevés et de plus beaux
personnages.

## Décision

### Tailles et salles

| | Tailles | Équipes | Salles |
|---|---|---|---|
| BedWars | 1 à 4 par équipe | 2 à 4 | 2 |
| Rush | 1 à 4 | 2 | 3 |
| The Towers | 1 à 4 | 2 | 3 |
| Hikabrain | 1 à 3 | 2 | 5 |

- Entrer dans un de ces jeux ouvre une fenêtre avec les tailles et le nombre de joueurs qui
  attendent. Le joueur va dans une salle déjà ouverte à cette taille, sinon une salle vide la prend.
- Une salle vide n'a pas de taille : aucune n'est réservée à un mode que personne ne joue.
- Le chat annonce une partie qui attend, avec un bouton pour la rejoindre.
- Deux équipes suffisent pour commencer. Une équipe ne dépasse jamais la taille choisie.
- **Entraînement** : seul, on joue contre la montre. Dès qu'un autre joueur arrive, une vraie
  partie se prépare.
- Après une coupure, un joueur retrouve sa salle et son équipe.
- **Soirée** : « Envoyer » répartit tout le monde. À 20, Hikabrain fait cinq parties en 2v2 et
  BedWars deux parties de dix. MineControl réunit les salles d'un même jeu pour le classement.

### Une arène par salle

- Chaque salle est une vraie arène, avec sa propre copie de la carte, plus à l'est. Le
  plugin d'arènes ne sait pas jouer deux parties dans une seule.
- Les fonctions sont écrites une fois et produites pour chaque salle. Un test vérifie que les salles
  d'un jeu ne diffèrent que par leur place. Une explosion ou un nettoyage reste dans sa salle.

### Personnages

- Les tenues sont peintes par le code (`personnages.py`) et envoyées avec le pack de textures :
  marchands et forgerons aux couleurs de leur équipe, samouraï, marchande de thé, maître du dojo et
  les deux duellistes. Chapeaux, coiffures, sabres, marteau et éventail sont des modèles en volume.
- Un personnage se tourne vers le joueur le plus proche à moins de 6 blocs, puis reprend sa place.

### Défauts corrigés

- À métal égal, la hache frappe moins fort que l'épée.
- L'inventaire ne fabrique plus rien pendant les jeux.
- Une vigne lumineuse cueillie repousse : en quelques secondes dans le hub, avant la partie suivante
  dans une arène.
- Les quatre jeux de PvP et Hide and Seek sont annoncés dès 2 joueurs.

## Conséquences

- Le fichier des mini-jeux passe de 3,4 à 4,3 Mo, avec deux fois plus de petits fichiers. Une
  sauvegarde du serveur est un peu plus longue.
- La carte se redessine au premier démarrage après la mise à jour, en moins d'une minute.
- Le pack de textures pèse 97 Ko, sous les 100 Ko promis. Un nouveau dessin devra donc être léger.
- Avec 20 robots répartis dans les salles, un tick prend environ 5 ms, sur 50 disponibles.
- Les personnages n'ont été vus que dans un aperçu calculé : leur allure reste à regarder dans
  un vrai jeu.
