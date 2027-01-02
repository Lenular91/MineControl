# Les fenêtres de Hanami : liste, vérification en jeu, illustrations

Ce document accompagne l'[ADR 0108](adr/0108-des-fenetres-en-morceaux.md). Il dit quelles fenêtres sont faites de morceaux dessinés, comment les vérifier
en jeu, et comment remplacer une illustration.

## 1. Les fenêtres refaites

Les 101 fenêtres dessinées de l'archive passent toutes par le même constructeur (`tools/minigames/rendu/cadre.py`).

| Groupe | Fenêtres | Nombre |
|---|---|---|
| Boussole | accueil (à découvrir, en ce moment, favoris, récents), joueurs connectés, au hasard | 3 |
| Catégories | PvP, Élimination, Parcours, Mystère, Création | 5 |
| Entrée d'un jeu, une carte | TNT Run, Spleef, Murder, Loup-garou, Build Battle, Dé à coudre, Hanako, Kamikakushi, Block Party, Gun Game, Pictionary, Téléphone dessiné, L'imposteur | 13 |
| Entrée d'un jeu, plusieurs cartes | Jump, Dropper, Hide and Seek, Course de bateaux, Course en élytres | 5 |
| Entrée d'un jeu, taille des équipes | BedWars, Rush, Shiro, Hikabrain, The Towers, Bataille de peinture, Vol de bannière | 7 |
| Choix de l'équipe | les sept mêmes jeux | 7 |
| Profil | résumé, tous les jeux, cinq catégories sur sept pages | 9 |
| Succès | vue d'ensemble, sept pages avec les noms | 8 |
| Récompenses | celle de tout le monde, celle du fondateur | 2 |
| Fondateur | menu, envoyer vers un jeu, parties en cours, joueurs, trois confirmations | 7 |
| Boutiques | BedWars (boutique, améliorations), Rush (armurier, artificier, bâtisseur, tavernier), Shiro | 7 |
| Hide and Seek | choix de l'objet (trois villages), choix du bruit | 4 |
| Loup-garou | Cupidon, loups, voyante, sorcière, poison, chasseur, vote | 7 |
| L'imposteur | câbles, sceaux, fioles, feuilles, quatre ciels d'étoiles, talismans, message, recette, leviers, code, kimonos, carte, sabotage, vote | 17 |

Restent sans dessin, exprès : les fenêtres qui transmettent seulement un ordre (`mj_entrer_*`, `mj_voir_*`, `mj_lancer_*`, `mj_quitter`, `mj_lg_ferme`). Personne ne les voit.

**Il ne reste aucune fenêtre à convertir.** Restent à améliorer : les objets des boutiques, qui sont ceux du jeu.

## 2. Vérifier en jeu

Avant de commencer : mettre à jour un serveur d'essai, accepter le pack de textures proposé, et jouer à deux comptes si possible.

### Partout

1. Échelle de l'interface 2, puis 3, 4 et « Auto » (Options, Vidéo) : les cadres sont nets, aucun texte ne dépasse, rien n'est coupé en haut.
2. Passer la souris sur **chaque bord** d'un bouton : la surbrillance et l'infobulle couvrent tout le dessin, et rien en dehors.
3. Cliquer au bord gauche, au centre et au bord droit : même résultat.
4. Le nom court d'une carte ou d'un jeu a son nom entier dans l'infobulle.
5. « Retour » revient à la fenêtre d'avant, « Accueil » à l'accueil.

### Fenêtre par fenêtre

| Ouvrir | À faire | Attendu |
|---|---|---|
| Boussole | compte neuf, puis un autre joueur attend au Spleef | « À découvrir », puis « En ce moment » avec le cadre rose et le nombre de joueurs |
| Boussole | F sur un jeu, puis « Favoris » et « Récents » | l'étoile apparaît, le jeu est dans la page, elle reste après une reconnexion |
| Une catégorie | clic gauche, Maj + clic gauche, clic droit, F, « Y aller » | fenêtre du jeu, jouer, regarder, favori, téléportation au quartier |
| Fenêtre d'un jeu à une carte | un autre joueur attend | « 1 attend » sous « Jouer » ; « Sois le premier » quand il n'y a personne |
| Choix de l'équipe | deux joueurs choisissent rouge | « 2 » dans le coin de la case rouge |
| Au hasard | « Un autre », puis « Jouer » | le jeu proposé change, puis s'ouvre |
| Joueurs | un ami en partie | clic gauche le rejoint, clic droit le regarde |
| BedWars (et les six autres) | un joueur attend en duo | le cadre « Duo » brille avec le nombre ; choisir une équipe change son cadre |
| Élytres, bateaux, dropper, jump | passer sur une carte | nom entier, record, ton temps ; l'état change quand une partie est en cours |
| `/profil` | regarder le résumé, chaque catégorie, « Tous » | les nombres sont les mêmes dans le résumé et dans les pages ; le titre porté et le jeu le plus joué sont les bons |
| Succès, vue d'ensemble | les trois boutons de gauche, un clic, Maj + clic gauche sur un succès débloqué | chaque bouton garde les siens ; le clic ouvre la page où il est nommé ; Maj porte le titre |
| Succès | un succès verrouillé, un débloqué, un porté | cadenas et progression ; coche verte ; cadre rose et « Porté ». Cliquer porte ou retire le titre |
| Récompenses | les mêmes trois états | image éteinte et cadenas ; image claire ; coche. Cliquer met ou enlève |
| Fondateur | arrêter une partie, expulser un joueur | la fenêtre dit quoi et qui ; « Annuler » revient à la liste |
| Boutiques | acheter avec trop peu, puis assez de minerai | le prix dit ce qui manque ; assez : l'objet arrive, le minerai est pris une fois |
| Hide and Seek | choisir un objet, faire du bruit | l'objet devient le joueur ; le son part |
| Loup-garou, à 6 | chaque rôle, puis le vote | seuls les joueurs possibles sont cliquables, le choix est pris une fois |
| L'imposteur, à 4 | chaque tâche, la carte, le sabotage, le vote | la tâche finit, le nombre de votes est juste |

### Sans le pack, et sur un ancien serveur

1. Refuser le pack : chaque fenêtre a un titre simple et chaque bouton un objet parlant (flèche pour revenir, émeraude pour jouer, œil pour regarder).
   Tout se clique comme avant.
2. Mettre à jour un serveur de la version précédente (arrêté) : profils, records, succès, récompenses portées et favoris sont les mêmes qu'avant.

### Ce que les outils vérifient déjà

- **La construction s'arrête** si deux zones se touchent, si un bouton sort de la fenêtre ou si un texte dépasse de son cadre.
- **Les tests** dessinent chaque fenêtre comme le client, dans tous ses états : chaque zone cliquable est sous un dessin, aucun dessin ne sort, aucune lettre ne manque.
- **Les robots** ouvrent toutes les fenêtres sur un vrai serveur et y cliquent (`tools/robots/menus.py`).

## 3. Illustrations

Chaque jeu, chaque catégorie, chaque fenêtre commune et chaque carte a maintenant son illustration à lui, et chaque jeu son icône. Elles
se remplacent une par une, sans toucher au code. Chaque source est une image de **1536 x 1024**, d'un seul grand sujet, sans texte.

| Source | Ce qu'elle donne | Taille finale | Zone du sujet |
|---|---|---|---|
| `jeu_<jeu>.png` | le bandeau ; et la grande image, pour un jeu à une seule carte | 152 x 46 à droite du bandeau ; 168 x 78 | x de 600 à 1350, y de 330 à 690 |
| `categorie_<famille>.png` | le bandeau d'une page de la boussole | 152 x 46 | la même |
| `fenetre_<fenêtre>.png` | le bandeau du profil, des succès, des récompenses, du fondateur, du hasard ou des joueurs | 152 x 46 | la même |
| `carte_<jeu>_<n>.png` | la miniature de la carte numéro n | 96 x 40 | x de 330 à 1000 : le nombre de joueurs est en haut à droite |
| `icone_<jeu>.png`, un carré de 1024 x 1024 sur fond vert uni ou transparent | l'icône avant le titre | 48 x 44 au plus | tout l'objet |
| `planche_cartes_<n>.png` | six miniatures, en deux colonnes et trois lignes séparées par des bandes noires | 96 x 40 | un peu à gauche du milieu de chaque case |

1. Poser les sources dans un dossier hors de Git, `dist/outils-session/illustrations/a-integrer/`.
2. Lancer `backend/.venv/Scripts/python -X utf8 tools/dev/illustrations.py --dry` : il n'écrit que des aperçus, avec les cadrages et chaque image avant et après.
3. Un cadrage ne va pas : le régler dans `tools/minigames/images/cadrages.json`, séparément pour le bandeau et la grande image,
   avec `clarte` si une scène est trop sombre. Les bandes d'une planche sont
   cherchées là où elles sont vraiment ; sinon, ses six cases s'y donnent à la main.
4. Lancer la même commande sans `--dry`, puis construire.

Les images finales, l'outil et les cadrages sont dans le dépôt. Les sources, trop lourdes, sont à sauvegarder à part.
