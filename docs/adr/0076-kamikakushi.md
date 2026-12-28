# 0076 - Kamikakushi, une aventure d'horreur en chapitres

- **Complète** : [ADR 0053](0053-mini-jeux.md) (les mini-jeux), [ADR 0070](0070-cartes-en-structures.md) (les cartes)
  et [ADR 0074](0074-hanako.md) (Hanako)

## Contexte

Hanako est une partie qu'on rejoue : une carte, un monstre, des objets à trouver. La demande est autre : une longue
histoire à vivre à plusieurs dans la même équipe, dans des décors sombres comme une forêt, avec beaucoup de bruits et de
sursauts. Les contraintes restent les mêmes : aucun mod, un seul serveur Paper, le style japonais.

« Kamikakushi » veut dire « caché par les dieux » : le nom donné autrefois aux disparitions inexpliquées. L'histoire
s'appuie sur ce folklore, jamais sur un lieu ou un drame réel.

## Décision

- **Une suite de scènes**, et non une partie libre. Un seul nombre dit où en est l'histoire ; chaque scène a sa fonction
  d'ouverture et sa fonction de chaque tick. Les chapitres suivants s'ajoutent à la suite.
- **Livrer par chapitres.** L'arrêt et la forêt d'abord, pour juger l'ambiance avec de vrais joueurs avant de
  construire le village et la fin.
- **Le train existe deux fois**, l'un au-dessus de l'autre : celui qui roule, où les arbres défilent aux fenêtres, et le même à
  l'arrêt dans la forêt. Le passage se fait dans le noir.
- **Le chemin se répète vraiment.** La forêt contient trois tronçons identiques. Un joueur qui arrive au bout est déplacé d'un
  tronçon, sans rien voir : même place, même regard, décor identique au bloc près.
- **La lumière change de camp.** Pour sortir du chemin, toute l'équipe doit éteindre ses lampes. Dans la
  clairière, une lampe allumée trahit.
- **Un, deux, trois, soleil.** Celle qui compte a le dos tourné ; quand elle se retourne, qui bouge ou éclaire est
  pris. Elle compte jusqu'au nombre de joueurs plus un.
- **La forêt ment à un seul joueur à la fois** : pas qui s'arrêtent après les siens, silhouettes, visages, et messages
  sous le nom d'un ami. Ces messages imitent le chat, mais ne viennent que du jeu : phrases fixes et sans
  conséquence, montrées à une seule personne, jamais publiées ni enregistrées. Le guide prévient les joueurs.
- **Trois chasseurs, trois règles.** Le contrôleur du train voit qui est debout, éclairé ou dans l'allée ; celle qui compte
  voit qui bouge ; ce qui rampe dans le terrier n'a pas d'yeux et entend. Aucune habitude ne sert deux fois.
- **Le terrier est un labyrinthe de seize salles** reliées par des tunnels droits. La créature lit son chemin dans une table
  calculée à la fabrication. Un fil rouge passe par toutes les salles utiles : on se perd de peur, pas faute d'indication.
- **Nos propres sons.** Cris, murmures, rires, tambours et ambiances sont calculés par `sons.py`, sans enregistrement ni
  emprunt. Ceux qui sont en stéréo s'entendent dans la tête du joueur, les autres viennent d'un endroit.
- **Nos propres visages.** `visages.py` dessine des têtes en relief éclairées par-dessous, en plusieurs images qui se suivent.
- **Une frayeur personnelle toutes les 45 à 95 secondes** en plus de celles de l'histoire, tirée parmi neuf sortes, jamais
  pendant une chasse. Certaines sont fausses : le son monte et rien ne vient.
- **Personne n'est éliminé.** Un joueur pris est libéré par un ami ; si tous sont pris, le passage recommence et les poupées
  rendues restent. Une histoire se suit jusqu'au bout.
- **Le groupe reste ensemble.** Quand le premier passe une étape, les autres ont dix secondes, puis la forêt les ramène
  près de lui. Un retardataire arrive à côté d'un ami.

## Conséquences

- La fabrication s'arrête si un lieu de l'histoire ne peut pas être atteint, si une haie ne ferme pas le passage qu'elle doit
  fermer, ou si les tronçons du chemin diffèrent.
- Le pack de textures dépasse 150 Ko avec les nouveaux visages : la limite promise passe à 200 Ko, puis à 2 Mo avec les sons.
- Mesuré avec huit robots : moins de 3 ms par tick en moyenne, pour 50 disponibles.
- Le hub gagne une petite gare et un sentier. Il se redessinait par-dessus l'ancien et gardait des morceaux d'arbres : tout
  ce qui dépasse du sol est maintenant effacé avant.
- La lampe de Hanako est partagée par les deux jeux (`lampe.py`).
- Les sons et les visages sont des fichiers du dépôt : la fabrication ne fait que les lire. Les refaire demande `numpy` et
  `scipy`, que l'application n'utilise pas.
- Un personnage tué se voit mourir pendant une seconde. Chacun est donc emmené loin avant de disparaître
  (`efface.py`), dans tous les jeux ; un test le vérifie.
- Premier retour de vrais joueurs (28 décembre 2026) : trop court, pas assez effrayant. D'où le contrôleur, les fusibles, le
  terrier, les poupées en plus, les sons et les visages ci-dessus.
- La peur, la durée et la vitesse de la poursuite ne se jugent pas avec des robots : les réglages sont en tête de
  `kamikakushi.py`, à revoir après de vraies parties.
