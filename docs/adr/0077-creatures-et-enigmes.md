# 0077 - Créatures sculptées et énigmes pour les jeux d'horreur

- **Complète** : [ADR 0074](0074-hanako.md) (Hanako) et [ADR 0076](0076-kamikakushi.md) (Kamikakushi)
- **Remplace** : dans ces deux ADR, les personnages faits avec un corps de joueur

## Contexte

Deuxième partie de Kamikakushi avec de vrais joueurs (28 décembre 2026), trois retours :

- les monstres ont la forme d'un joueur avec une autre peau, ce qui casse la peur dans les deux jeux ;
- l'histoire se termine en 15 minutes, parce qu'on court d'un bout à l'autre ;
- il manque des énigmes pour un jeu présenté comme une longue histoire.

## Décision

### Des créatures sans mod

- **Un squelette d'objets affichés.** Chaque créature est faite de plusieurs os. Un os est un `item_display` porté par une racine
  invisible, et sa forme est un modèle du pack de textures. Le jeu ne déplace que la racine, comme il déplaçait le personnage.
- **Les poses sont calculées à la fabrication** par `sculpture.py`. Le client dessine lui-même le mouvement entre deux
  poses : le serveur n'envoie que quelques ordres par seconde.
- **La créature choisit seule son allure** d'après la vitesse de sa racine : repos, marche ou course. Le jeu ne demande que les poses
  qui ont un sens dans l'histoire.
- **Dessinées par le code** (`monstres.py`) : ni modèle ni texture empruntés.
- **Une seule scène garde des silhouettes de joueurs**, parce que la ressemblance y fait la peur.

### Des énigmes à plusieurs

Une ou deux par lieu, dans `enigmes.py`. Leur solution est tirée au sort à chaque partie :

- **le cadenas de la cabine** : trois billets, et le quai de chaque gare affiché au fond d'un wagon ;
- **le tableau électrique** : trois fusibles pour quatre bornes, et le schéma à l'autre bout du train ;
- **les quatre gardiens** : des statues à tourner, dont chaque vers n'est soufflé qu'à un seul joueur ;
- **les cloches** : un air à rejouer, plus long à chaque manche ;
- **les stèles** : une poupée pour chaque disparu, d'après ce que son porteur voit d'elle ;
- **les deux cœurs du terrier** : deux salles à tenir en même temps.

Chacune se fait aussi seul : tous les vers viennent alors au même joueur, et les cœurs laissent trente secondes pour aller de l'un à l'autre.

### Ne plus traverser l'histoire en courant

- **Le souffle** : cinq secondes de course, puis il faut le reprendre. Il se lit sur la barre d'expérience.
- **Jamais pendant une poursuite** ni dans la fuite finale : la limite allonge l'exploration, elle ne fait perdre personne.

### Personne ne reste bloqué

Sur une même énigme, la forêt murmure un indice après deux minutes, un meilleur après quatre, et la réponse après six. Aucun
autre écran d'aide.

## Conséquences

- La fabrication s'arrête si le terrier n'offre pas assez de paires de salles assez éloignées pour les deux cœurs.
- Les modèles s'ajoutent au pack de textures, qui reste sous les 2 Mo promis.
- Mesuré avec huit robots : 4 à 5 ms par tick en moyenne, pour 50 disponibles.
- La durée annoncée avant (30 à 45 minutes) était une estimation, et elle était fausse. Mesuré cette fois : un
  robot qui connaît toutes les réponses, marche au rythme d'un joueur et n'est jamais attrapé met 12 min 36 s. C'est un
  minimum ; la durée d'une première partie ne se connaîtra qu'avec de vrais joueurs.
- Les réglages sont en tête de `enigmes.py` : longueur de la course, délais des indices, notes des cloches.
- Un robot ne juge ni la peur ni la difficulté d'une énigme : à revoir après une vraie partie.
