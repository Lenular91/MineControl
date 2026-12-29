# 0089 - Bataille de peinture

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0062](0062-jeux-pvp.md)

## Contexte

- Un jeu d'équipe où l'on gagne sans forcément éliminer les autres : le terrain compte plus que les combats.
- Le score affiché doit être vrai à chaque instant. Compter toute la carte à chaque seconde coûterait trop cher.

## Décision

- **Une feuille géante sur le bureau d'un calligraphe.** Les livres, les paravents et les rouleaux se peignent aussi. Les deux côtés sont
  identiques.
- **Trois minutes, deux équipes.** Celle qui a peint le plus de papier gagne.
- **Un pinceau de 40 tirs** qui se remplit vite sur sa couleur, et **un seau** qui fait une grande tache toutes les 8 secondes.
- **On court plus vite sur sa couleur, on traîne sur l'autre.**
- **Chaque tache compte ce qu'elle change.** Ce qui est gagné par une équipe est retiré à l'autre au même instant. Le total est donc exact,
  sans jamais relire la carte.
- **Seul, il faut peindre la moitié de la feuille** le plus vite possible.

## Conséquences

- La carte utilise le blanc, le rose et le bleu clair pour la peinture seulement : le décor n'a aucun bloc de ces couleurs-là.
- Trois parties peuvent se jouer en même temps, chacune sur sa feuille.
- Le profil garde le plus grand nombre de cases peintes en une partie.
