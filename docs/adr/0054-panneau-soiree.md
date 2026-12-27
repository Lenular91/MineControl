# 0054 - Panneau de soirée des mini-jeux

## Contexte

Un serveur de mini-jeux ([ADR 0053](0053-mini-jeux.md)) laisse chaque joueur
choisir son jeu. Pendant une soirée, l'utilisateur veut décider du prochain
jeu, y envoyer tout le monde et suivre les scores. Ses serveurs déjà créés
doivent aussi pouvoir recevoir ces nouveautés.

## Décision

La fiche d'un serveur de mini-jeux a un onglet « Soirée » : prochain jeu,
rappel au hub, classement, manches jouées et mise à jour des fichiers.

### Ordres

Les ordres sont des fonctions de notre datapack (`soiree/aller_<jeu>` et
`soiree/rappel`), lancées depuis la console. L'interface n'envoie que
l'identifiant d'un jeu connu. L'envoi est refusé pendant une manche. Un rappel
en pleine manche demande une confirmation et la manche ne compte pas.

### Scores

Les plugins n'enregistrent pas les résultats. Les réglages des arènes font
donc écrire dans la console la phase d'un jeu, l'endroit où se trouve chaque
joueur et son rang à sa sortie. MineControl lit ces lignes en entier : un
message du chat commence toujours par le nom de son auteur et ne peut pas les
imiter.

- Victoire 3 points, deuxième 2, troisième 1. Le dernier n'a rien : à deux
  joueurs, seul le vainqueur marque.
- Temps écoulé : 1 point pour chaque joueur encore en jeu. Une course suit
  d'autres règles ([ADR 0055](0055-jump.md)).
- Une manche sans vainqueur (rappel, arrêt du serveur) n'est pas gardée.

Chaque manche est une ligne de `minigame_rounds` (migration `0027`). « Nouvelle
soirée » change la date à partir de laquelle les points s'additionnent, sans
rien supprimer.

### Classement dans le hub

Le jeu ne connaît pas les points : c'est MineControl qui les additionne. Il donne
donc les deux classements au datapack en une seule commande,
`function minijeux:classement/maj {soiree:[…],general:[…]}`, quand le serveur est
prêt (`ready_listeners` du gestionnaire de processus), après chaque manche et à
chaque « Nouvelle soirée ».

- La place du hub montre la soirée, la pagode toutes les manches depuis le début :
  dix lignes au plus, et seulement les joueurs qui ont au moins un point. Sans
  aucun point, le panneau le dit.
- Les trois premiers sont des mannequins au nom du joueur : le jeu trouve
  lui-même leur apparence. À égalité, la couleur suit la place et non la marche.
- Le datapack garde les classements dans un stockage. Il les affiche donc encore
  après une mise à jour qui redessine le hub.
- Les pseudos viennent de la console, limités aux lettres, aux chiffres et à `_` :
  rien d'autre n'entre dans la commande.
- Un datapack plus ancien n'a pas cette fonction : MineControl ne lui envoie rien.

### Réponses de la console

La règle `send_command_feedback` est coupée : sinon, les opérateurs liraient
dans le chat chaque ordre donné par la console. En contrepartie, ils ne voient
plus la réponse de leurs propres commandes.

### Mise à jour d'un serveur

`assets/minigames.zip` porte un numéro de révision, copié dans le datapack. Un
serveur qui n'en a pas est à la révision 1. Sur un serveur arrêté, la mise à
jour :

1. prépare à part les réglages, lus dans les plugins installés, et le datapack ;
2. déplace les anciens fichiers dans `minigames-previous` ;
3. met les nouveaux en place, le datapack en dernier.

Si un fichier ne peut pas être remplacé, les anciens reviennent. Le monde, les
scores et `spigot.yml` ne sont pas touchés. Dans `server.properties`, seules
les lignes du pack de textures changent. Les réglages de plugins modifiés à la
main sont remplacés, ce que la confirmation annonce.

## Limites

- Les scores suivent la console : une manche jouée pendant que MineControl est
  fermé n'est pas comptée.
- Un joueur est reconnu par son pseudo. S'il en change, ses points restent à
  l'ancien.
- La mise à jour ne change pas la version des plugins. Elle installe ceux que le serveur n'a jamais eus
  ([ADR 0071](0071-groupes-et-liste-des-joueurs.md)).
- Les scores ne sont pas dans le fichier d'export d'un serveur.
