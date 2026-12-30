# 0092 - Téléphone dessiné

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0091](0091-pictionary.md)

## Contexte

- Le jeu est drôle quand personne ne voit la suite avant la fin : chacun doit être vraiment seul devant sa toile.
- Avec huit joueurs, soixante-quatre étapes doivent être gardées, puis montrées dans l'ordre.

## Décision

- **Une phrase, un dessin, une phrase…** Chaque histoire passe d'un joueur à l'autre, jamais deux fois par le même. Il y a autant d'étapes que de
  joueurs, de trois à huit.
- **Un atelier par joueur**, fermé, avec la même grande toile que le Pictionary. Un spectateur attend dans la salle et ne voit rien avant la fin.
- **On écrit dans un livre ou avec `/d`.** Une phrase est coupée à 90 caractères et affichée telle quelle, jamais exécutée.
- **« J'ai fini » passe à la suite** dès que tout le monde est prêt. On peut reprendre son dessin tant qu'il manque quelqu'un.
- **Le théâtre raconte chaque histoire à la fin**, étape par étape, sur un grand écran. Le chat garde le récit et le nom des auteurs.
- **Des coups de cœur plutôt que des points.** Pendant le théâtre, chacun en donne un par image. L'auteur le plus aimé gagne.
- **Rien ne bloque la partie** : sans phrase, une idée est proposée ; sans dessin, le suivant invente ; un joueur qui part laisse sa place vide.
- **À la fin, tout est effacé.** Ni les phrases ni les dessins ne restent sur le serveur.

## Conséquences

- Le jeu demande trois joueurs, et s'arrête s'il en reste moins de deux.
- Des robots ont joué des parties complètes, à trois et à huit.
- La maison mesure environ 290 blocs de côté. Le jeu refuse, sans le dire, de charger plus de 256 zones de 16 blocs en une commande : les grandes
  cartes sont chargées en plusieurs fois, et un test le vérifie.
