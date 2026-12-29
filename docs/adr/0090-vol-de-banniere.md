# 0090 - Vol de bannière

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0062](0062-jeux-pvp.md)

## Contexte

- Un « capture the flag » vit de ses chemins : avec un seul passage, les défenseurs gagnent toujours.
- Une bannière ne doit jamais se perdre : son voleur peut mourir, tomber dans le vide ou se déconnecter.

## Décision

- **Une vallée, deux saisons.** Un fort sous les érables rouges, l'autre sous la neige. Une seule moitié est dessinée, l'autre est son reflet :
  personne n'est avantagé.
- **Trois chemins et un souterrain** : le grand pont, la crête et son arbre couché, la forêt et ses pierres dans l'eau. Le souterrain part de la
  forêt et sort dans la cour du fort.
- **Trois états pour une bannière** : au fort, portée, au sol. Au sol, son équipe la renvoie d'un simple contact ; sinon elle rentre seule après
  15 secondes. Dans le vide, ou si le voleur quitte le jeu, elle rentre aussitôt.
- **Il faut avoir la sienne pour marquer.** Deux bannières volées en même temps obligent donc à attaquer.
- **Le voleur se voit** : il brille à travers les murs, porte la bannière sur la tête et court un peu moins vite.
- **Première équipe à trois bannières.** Après 12 minutes, l'équipe en tête gagne ; à égalité, la prochaine bannière décide.
- **Le même équipement pour tous**, rendu à chaque retour : épée, arc, charges de vent et une pomme dorée. Une autre pomme apparaît sur le pont.
- **Seul, c'est une course contre la montre** : voler la bannière et la rapporter.

## Conséquences

- La construction s'arrête si un des chemins est coupé. Un robot les a parcourus sur un vrai serveur.
- Trois parties peuvent se jouer en même temps.
- Les très grandes cartes se redessinent maintenant par petites étapes : le serveur ne reste plus figé dix secondes d'affilée.
