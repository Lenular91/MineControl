# 0097 - Six cartes d'élytres

- **Complète** : [ADR 0087](0087-course-en-elytres.md), [ADR 0069](0069-choix-de-la-carte.md), [ADR 0096](0096-six-pistes-de-bateau.md)

## Contexte

- La course en élytres n'avait que deux cartes, la Vallée et la Mer du dragon.
- Les fonctions du datapack approchaient de 100 000 lignes, la limite fixée pour garder la mémoire au même niveau.

## Décision

**Quatre nouvelles cartes**, choisies au portail :

| Carte | Ce qu'on y trouve | La remontée |
|---|---|---|
| Gorge des érables | un canyon d'automne, 35 cascades, 23 ponts, un renard à neuf queues | un puits rond dans la roche |
| Néo-Edo | 126 tours, des enseignes dessinées à la main, des voitures volantes, des carpes de lumière | une halle de verre |
| Jardin du géant | un bonsaï de 200 blocs, une théière, un chat endormi, des insectes | des vents en spirale autour de l'arbre |
| Royaume de Yomi | une lune rouge, un lac de sang, le juge des enfers, une lanterne qui rit | les côtes d'un squelette géant |

- **Un outil commun** (`relief.py`) trace le parcours, creuse autour de lui et tient le décor à distance. La construction calcule le vol comme
  le jeu et s'arrête si une course ne peut pas être finie, comme pour les deux premières cartes.
- **Chaque carte a ses records, son ciel et ses propres lieux** (biomes), donc ses particules. Plusieurs courses peuvent avoir
  lieu en même temps.
- **Aucun bloc qui tombe au-dessus du vide.** L'intérieur caché des cartes n'est pas posé : du gravier au fond d'une rivière tombait. Un test le vérifie.

**Des réparations plus courtes** : entre deux manches, les plantes et les petits décors des arènes de duel sont remis par des structures quand il
en fallait plus de 600 commandes. Les vignes du hub aussi.

## Conséquences

- Les fonctions passent sous 94 000 lignes, malgré quatre cartes de plus.
- Le fichier des mini-jeux passe de 21 à 33 Mo. La mise à jour redessine les cartes au premier démarrage, en moins de trois minutes sur
  le PC de test.
- Les joueurs téléchargent un nouveau pack de textures (les vignettes du choix de la carte).
