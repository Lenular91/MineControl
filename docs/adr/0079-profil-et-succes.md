# 0079 - Profil du joueur, succès et récompenses visuelles

- **Complète** : [ADR 0054](0054-panneau-soiree.md), [ADR 0072](0072-titres-des-joueurs.md)

## Contexte

- Le hub montre un classement, mais un joueur ne voit ni ses parties, ni ses victoires, ni ses records.
- MineControl garde les manches, seulement quand il est ouvert, et ne connaît que les places : pas une flèche ratée, ni une chute.
- Une récompense qui aiderait à jouer fausserait les parties.

## Décision

- **Le jeu compte lui-même.** Une partie est comptée quand le joueur en sort, avec ce que le jeu sait de lui. Les
  nombres sont gardés dans le monde : le profil est juste même si MineControl était fermé.
- **Les anciennes manches sont reprises.** À chaque démarrage, MineControl donne celles qu'il a gardées. Le jeu ne
  prend un nombre que s'il est plus grand que le sien : le répéter ne change rien.
- **Seul, on ne gagne pas.** Une partie jouée sans personne ne compte que si on finit une course ou si on sort d'un jeu
  d'horreur. Dans les jeux d'horreur, sortir est une victoire, même seul.
- **28 succès**, qui sont de vrais succès de Minecraft : une annonce à l'écran, et la page de la touche L. Chacun donne
  un titre. Certains donnent aussi une des 7 traînées ou un des 6 effets de victoire.
- **Rien n'aide à gagner.** Le titre et la traînée ne se voient qu'au hub. L'effet se joue à la fin de la partie, jamais
  dans un jeu d'horreur, où il gâcherait la fin.
- **Le titre est sous le pseudo**, jamais dedans : MineControl lit les pseudos dans la console.
- **Trois fenêtres du menu Hanami** (profil, succès, récompenses), ouvertes par un objet du hub ou `/profil`.

## Conséquences

- (Janvier 2027) Les succès s'ouvrent sur une vue d'ensemble, 28 par page, avec trois filtres ; le résumé dit le titre porté et le jeu le plus
  joué. Pas de taux de victoire : on perd souvent à vingt. Pas de meilleure série non plus : le monde ne garde que la série en cours.
- Les numéros des succès, des traînées et des effets sont gardés par les mondes : on en ajoute à la fin, sans jamais
  changer l'ordre.
- Un nouveau jeu doit dire ce qui est une faute (`mj_pr_faute`) et quel est son record.
- Le succès « Jouer à tous les jeux » demande un jeu de plus à chaque ajout. Qui l'a déjà le garde.
- « Nouvelle soirée » ne touche pas aux profils. Un nouveau monde les efface, puisqu'ils sont dedans.
