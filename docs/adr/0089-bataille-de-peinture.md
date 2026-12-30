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

## Suite : la sortie et les sons (2026-12-30)

- **Un joueur était renvoyé au hub en pleine partie.** On garde le clic droit enfoncé pour peindre, et la molette passe de la première case
  à la dernière, celle de « Quitter la partie » : un cran de trop lançait le compte à rebours, qui continuait une fois le pinceau repris.
  Le succès affiché au même moment n'y était pour rien : les succès sont donnés à la sortie d'une partie.
- Le retour au hub s'annule donc dès que l'objet n'est plus en main. Cela vaut pour tous les jeux.
- **Moins de bruit.** Chaque tir jouait trois sons, plus celui d'un objet ramassé à chaque recharge, jusqu'à cinq fois par seconde. Le
  pinceau fait un frottement doux, deux fois par seconde au plus par joueur ; le bruit de la boule de neige, que Minecraft joue lui-même, est retiré du pack de textures, la recharge est
  muette et les taches sont discrètes. Seul le seau s'entend à chaque fois.
