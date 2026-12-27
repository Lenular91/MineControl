# 0073 - Menu du fondateur, dans le jeu

- **Complète** : [ADR 0054](0054-panneau-soiree.md) (la soirée menée depuis MineControl) et
  [ADR 0072](0072-titres-des-joueurs.md) (le titre)

## Contexte

La personne qui mène une soirée joue aussi. Pour envoyer tout le monde dans un jeu ou débloquer une partie, elle
devait quitter Minecraft et revenir à MineControl. Certaines actions n'existaient nulle part : lancer une partie sans
attendre, en arrêter une seule, afficher une annonce, rejoindre un joueur.

## Décision

- **Un menu pour le fondateur seul.** Il s'ouvre avec un objet au hub et dans les salles d'attente, ou avec
  `/fondateur`. Six boutons : Envoyer, Rappeler, Lancer, Arrêter, Annonce, Joueurs. Les admins n'ont rien de plus.
- **Le titre ouvre le menu.** « ♛ FONDATEUR » donne donc maintenant des droits, limités à cette liste. L'objet,
  les commandes et les clics passent par le data pack, qui vérifie le titre à chaque ordre.
- **Le texte d'une annonce n'est jamais une commande** : il est gardé dans un stockage du jeu, comme `/loup`.
  Un guillemet ou une barre inverse le fait refuser. Au-delà de 40 lettres, il ne tiendrait pas à l'écran : le
  titre renvoie alors au chat.
- **Lancer demande d'être opérateur.** Seule une commande de BattleArena passe au début de la partie, et le plugin la
  réserve aux opérateurs. Faire exécuter une commande « en tant qu'opérateur » par un menu a été écarté : une
  erreur donnerait tous les droits. Sans ce droit, le menu dit ce qui manque.
- **Arrêter ne touche qu'une salle.** Ses joueurs reviennent au hub, la manche ne compte pas, les autres parties
  continuent.
- **Pas de triche** : le fondateur ne peut pas rejoindre un joueur pendant qu'il joue lui-même. S'il ne joue pas, il
  regarde la partie en volant, auprès du joueur. TNT Run, Spleef et quelques autres jeux ne se regardent que du balcon.
- **Une question avant** d'expulser, d'arrêter une partie, ou de rappeler tout le monde pendant une partie.
  L'expulsion déconnecte, sans bannir.

## Conséquences

- Le titre suit un pseudo. Il faut garder la vérification des comptes (`online-mode`), sinon n'importe qui peut
  prendre ce pseudo, et le menu avec.
- On ne clique pas dans une fenêtre en mode spectateur : le menu demande de revenir au hub d'abord.
- Les fenêtres ont trois nouveaux fonds : les joueurs téléchargent un nouveau pack de textures (moins de 120 Ko).
- Les serveurs existants reçoivent le menu avec « Mettre à jour », une fois arrêtés.
- **Un opérateur n'a pas le double saut du hub** : Akropolis le refuse à qui peut utiliser `/fly`. Comme « Lancer » demande d'être
  opérateur, le hub donne le vol aux opérateurs à chaque arrivée, et les jeux le retirent.
- **Un opérateur ne peut pas casser le hub par erreur.** Akropolis donne aux opérateurs le droit d'y casser et d'y poser
  des blocs (`akropolis.block.*`). `permissions.yml`, que Paper lit avant les plugins, définit ce groupe en premier et le
  refuse à tous. Au démarrage, la console signale que cette permission existe déjà : c'est normal. Pour modifier le hub
  exprès, il reste les commandes (`/setblock`, `/fill`), mais une mise à jour de la carte le redessine.
