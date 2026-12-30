# 0070 - Les cartes des mini-jeux sont des structures

- **Remplace en partie** : [ADR 0053](0053-mini-jeux.md) (la façon de dessiner le hub et les arènes)

## Contexte

Le hub et les arènes étaient dessinés par des commandes `fill` et `setblock`, dans les fonctions du
datapack. Minecraft garde chaque ligne d'une fonction en mémoire tant que le serveur tourne, même
quand elle ne sert qu'une fois. Avec les neuf cartes de l'[ADR 0069](0069-choix-de-la-carte.md), il y
en avait 771 000.

Mesuré sur un serveur Paper 26.1.2, après un nettoyage complet de la mémoire Java : 1 541 Mo occupés,
pour les 2 Go donnés par défaut. Les terrains des neuf cartes n'en prenaient que 6 Mo. Un rechargement
du datapack arrêtait le serveur, faute de mémoire.

## Décision

- **Chaque dessin est une structure**, un fichier `.nbt` lu par `place template` au moment de poser la
  carte (`tools/minigames/structures.py`). Au démarrage suivant, il n'en reste rien en mémoire.
- **Les grands volumes restent des commandes**, à partir de 32 blocs d'un même matériau : il y en a
  peu, et ils prendraient plus de place en blocs. Ils sont posés avant la structure, eau comprise.
- **Ce qui pend ou flotte est posé après**, par des commandes : lanternes, nénuphars, buissons morts.
  Le jeu retire d'une structure ce que rien ne tient, alors que `setblock` l'accepte.

## Conséquences

- Mémoire occupée après un démarrage : 807 Mo au lieu de 1 541. Dessin complet : 32 secondes au lieu
  de 69. Environ 20 000 lignes dans les fonctions de dessin.
- Le monde obtenu a été comparé au dessin bloc par bloc, sur un monde vide puis par-dessus un monde
  existant : 174 écarts sur 4,5 millions de blocs dans les arènes, aucun dans le hub. L'ancienne
  méthode en laissait 188 : du bambou, des fleurs ou du gravier que rien ne tient.
- Les structures ne vivent en mémoire que le temps de la première mise en marche. Un redémarrage
  après une mise à jour libère environ 600 Mo.
- Le paquet livré passe d'environ 5 à 8 Mo.
- Les fichiers portent la version de données de Minecraft 26.1.2 : une version plus récente les
  convertit en les lisant.

## Suite : des morceaux, oubliés aussitôt

Avec 25 jeux, le dessin complet compte 6,8 millions de blocs. Lors d'un essai de mise à jour avec les 2 Go
donnés par défaut, la mémoire a manqué : une carte de 500 000 blocs est restée vide, et le serveur annonçait
pourtant « carte construite ».

- **Un fichier contient 60 000 blocs au plus.** Le jeu lit une structure d'un seul coup : une grande carte est
  coupée en tranches, là où le moins de blocs s'appuient sur leur voisin. Ceux-là sont posés après, un par un.
- **Chaque dessin est oublié dès qu'il est posé.** Le jeu garde toute structure lue jusqu'à son arrêt, soit
  360 Mo ici. Un bloc de structure en mode « coin », activé par de la redstone sous le hub, la lui fait lâcher.
- **Les deux cartes d'élytres se chargent l'une après l'autre**, et seulement pendant leur dessin.
- **Un morceau qui manque se voit** : un bloc témoin est vérifié après chaque pose. S'il manque, le serveur le dit
  dans sa console et redessine tout au démarrage suivant.

Mesuré ensuite sur la même mise à jour : plus aucun nettoyage complet de la mémoire Java, contre huit avant. Le
monde obtenu a été comparé à celui d'avant sur 72 millions de blocs : hors de la carte qui manquait, 52 ont changé,
de l'eau courante et une fleur.

## Suite : l'eau en dernier (30 décembre 2026)

- **L'eau et la lave se posent après les structures.** Posées avant, elles coulaient sous la carte par les trous du fond, encore vide : des
  centaines de milliers de blocs d'eau restaient pour toujours sous la Mer du dragon.
- **Un volume reste une commande à partir de 160 blocs**, au lieu de 64 : les nouveaux décors dépassaient presque la limite de lignes du jeu.
- **Une carte trop large se charge en plusieurs fois.** Le jeu refuse de charger plus de 256 tronçons d'un coup, et ne charge alors rien.
