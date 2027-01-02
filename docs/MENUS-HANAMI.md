# Les fenêtres de Hanami : liste, vérification en jeu, illustrations

Ce document accompagne l'[ADR 0108](adr/0108-des-fenetres-en-morceaux.md). Il dit quelles fenêtres sont faites de morceaux dessinés, comment les vérifier
en jeu, et quelles illustrations demander pour remplacer celles qui sont partagées.

## 1. Les fenêtres refaites

Les 100 fenêtres dessinées de l'archive passent toutes par le même constructeur (`tools/minigames/rendu/cadre.py`).

| Groupe | Fenêtres | Nombre |
|---|---|---|
| Boussole | accueil (à découvrir, en ce moment, favoris, récents), joueurs connectés, au hasard | 3 |
| Catégories | PvP, Élimination, Parcours, Mystère, Création | 5 |
| Entrée d'un jeu, une carte | TNT Run, Spleef, Murder, Loup-garou, Build Battle, Dé à coudre, Hanako, Kamikakushi, Block Party, Gun Game, Pictionary, Téléphone dessiné, L'imposteur | 13 |
| Entrée d'un jeu, plusieurs cartes | Jump, Dropper, Hide and Seek, Course de bateaux, Course en élytres | 5 |
| Entrée d'un jeu, taille des équipes | BedWars, Rush, Shiro, Hikabrain, The Towers, Bataille de peinture, Vol de bannière | 7 |
| Choix de l'équipe | les sept mêmes jeux | 7 |
| Profil | résumé, tous les jeux, cinq catégories sur sept pages | 9 |
| Succès | sept pages | 7 |
| Récompenses | celle de tout le monde, celle du fondateur | 2 |
| Fondateur | menu, envoyer vers un jeu, parties en cours, joueurs, trois confirmations | 7 |
| Boutiques | BedWars (boutique, améliorations), Rush (armurier, artificier, bâtisseur, tavernier), Shiro | 7 |
| Hide and Seek | choix de l'objet (trois villages), choix du bruit | 4 |
| Loup-garou | Cupidon, loups, voyante, sorcière, poison, chasseur, vote | 7 |
| L'imposteur | câbles, sceaux, fioles, feuilles, quatre ciels d'étoiles, talismans, message, recette, leviers, code, kimonos, carte, sabotage, vote | 17 |

Restent sans dessin, exprès : les fenêtres qui transmettent seulement un ordre (`mj_entrer_*`, `mj_voir_*`, `mj_lancer_*`, `mj_quitter`, `mj_lg_ferme`). Personne ne les voit.

**Il ne reste aucune fenêtre à convertir.** Restent à améliorer : les illustrations partagées (partie 3), et les objets des boutiques, qui sont ceux du jeu.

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
| Une catégorie | clic gauche, clic droit, F, « Y aller » | jouer, regarder, favori, téléportation au quartier |
| Au hasard | « Un autre », puis « Jouer » | le jeu proposé change, puis s'ouvre |
| Joueurs | un ami en partie | clic gauche le rejoint, clic droit le regarde |
| BedWars (et les six autres) | un joueur attend en duo | le cadre « Duo » brille avec le nombre ; choisir une équipe change son cadre |
| Élytres, bateaux, dropper, jump | passer sur une carte | nom entier, record, ton temps ; l'état change quand une partie est en cours |
| `/profil` | regarder le résumé, chaque catégorie, « Tous » | les nombres sont les mêmes dans le résumé et dans les pages |
| Succès | un succès verrouillé, un débloqué, un porté | cadenas et progression ; coche verte ; cadre rose et « Porté ». Cliquer porte ou retire le titre |
| Récompenses | les mêmes trois états | image éteinte et cadenas ; image claire ; coche. Cliquer met ou enlève |
| Fondateur | envoyer, arrêter une partie | une confirmation rouge, « Non » ne change rien |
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

Chaque jeu a déjà son bandeau. Mais il n'y avait que quelques dessins d'origine : plusieurs jeux partagent la même scène dans d'autres couleurs. Ces
illustrations peuvent être remplacées une par une, sans toucher au code.

### Où les poser

| Fichier, dans `tools/minigames/jeux/<jeu>/images/` | Taille finale | À demander (au moins) | Contenu |
|---|---|---|---|
| `banniere.png` | 344 x 46 | 1376 x 184 | le sujet dans les 130 points de droite, la moitié gauche calme et sombre, sans texte |
| `icone.png` | environ 44 x 44 | 512 x 512, fond transparent | un seul objet, lisible en tout petit |
| `carte.png` (jeu à une carte) | 168 x 78 | 1344 x 624 | la scène de la carte |
| `carte_<n>.png` (jeu à plusieurs cartes) | 100 x 44 | 1200 x 528 | la scène de la carte numéro n |

Une seule scène par jeu suffit pour le bandeau **et** la carte. Demander des planches de 1536 x 1024 avec six scènes égales (deux colonnes, trois lignes) séparées
par un trait noir : c'est ainsi que ChatGPT reste le plus régulier.

### Prompt commun

> Planche de 1536 x 1024 pixels : six illustrations rectangulaires de même taille, deux colonnes et trois lignes, séparées par des bandes noires de 16 pixels. Pixel art
> japonais détaillé, gros pixels nets et réguliers, sans flou ni dégradé lisse. Ambiance nocturne, palette commune : indigo #1b1430, violet #3a2258, rose
> sakura #ff8fc4, or #ffd68a ; chaque scène ajoute une seule couleur d'accent. Le sujet principal est à droite du cadre, grand et lisible même réduit
> à 100 pixels de large ; la partie gauche est calme. Aucun texte, aucun logo, aucun cadre, aucun personnage de face, rien qui dépasse. Les six scènes, dans l'ordre
> de lecture :

### Planche 1, jeux qui partagent un dessin

1. **Rush** : deux îles reliées par un pont étroit, un lit rouge et un lit bleu, de la TNT allumée au milieu. Accent orange.
2. **Hikabrain** : un mince pont de grès au-dessus du vide, un lit à chaque bout. Accent sable.
3. **Shiro** : deux châteaux japonais face à face, une tour avec un bassin d'eau lumineux au sommet. Accent vert jade.
4. **The Towers** : deux hautes tours carrées dans les nuages, un puits de lumière au fond de l'une. Accent turquoise.
5. **TNT Run** : un sol de sable et de TNT qui s'effondre sous des traces de pas, des trous ouverts sur la lave. Accent rouge.
6. **Spleef** : une arène ronde de neige trouée, une pelle plantée dans la glace. Accent bleu glace.

### Planche 2, jeux qui partagent un dessin

1. **Hide and Seek** : une ruelle de village aux lanternes, un tonneau avec deux yeux qui brillent. Accent violet.
2. **Murder** : un manoir japonais la nuit, l'ombre d'une lame sur une cloison de papier. Accent rouge sombre.
3. **Loup-garou** : un village endormi, un loup sur un rocher devant la pleine lune. Accent ambre.
4. **Hanako** : un couloir d'école abandonnée, la troisième porte entrouverte, une lueur verte. Accent vert pâle.
5. **Kamikakushi** : une file de torii dans une forêt de brume, une petite sandale oubliée au sol. Accent gris bleu.
6. **L'imposteur** : un navire volant japonais parmi les nuages, une voile rouge, une seule fenêtre allumée. Accent rouge laque.

### Planche 3, jeux qui partagent un dessin

1. **Jump** : des plateformes de bois et de nuages qui montent en spirale vers un torii. Accent vert clair.
2. **Dropper** : la vue plongeante d'un puits profond, des anneaux de lanternes, un cercle d'eau tout en bas. Accent bleu.
3. **Dé à coudre** : un plongeoir au-dessus d'un bassin carré, quelques blocs de laine colorés dans l'eau. Accent aigue-marine.
4. **Block Party** : une piste de danse en damier coloré, des lampions et des notes de musique. Accent rose vif.
5. **Bataille de peinture** : une feuille de papier géante, des éclats de peinture rose et bleue, un pinceau. Accent rose.
6. **Build Battle** : un jardin en construction, un échafaudage, un petit pavillon à moitié fini. Accent or.

### Planche 4, jeux restants et fenêtres communes

1. **Pictionary** : un chevalet avec un dessin de carpe inachevé, des pots de pinceaux. Accent jaune.
2. **Téléphone dessiné** : une chaîne de feuilles suspendues à un fil, chacune avec un dessin un peu différent du précédent. Accent corail.
3. **Gun Game** : une forge la nuit, dix armes sur un mur, des étincelles. Accent orange.
4. **Ton profil** : une table basse avec un carnet ouvert, une lanterne, une coupe. Accent or.
5. **Tes succès** : un autel avec des rubans et des médailles, des pétales. Accent or.
6. **Récompenses** : un coffre laqué entrouvert d'où sort une traînée de pétales lumineux. Accent rose.

### Planches 5 à 7, cartes encore dessinées par le code

Jump, Dropper, Hide and Seek et Course de bateaux ont des vignettes plus simples que celles des élytres.

- **Planche 5** : Ascension (spirale de bois vers le ciel), Falaise (paroi gelée en lacets), Squelette (squelette géant hors d'un marais, lune rouge), Village (rizières et
  toits de chaume), Port (quais et phare au couchant), Maudit (village abandonné, un puits, lune rouge).
- **Planche 6** : Puits (puits de pierre et lanternes), Abysses (récif, méduses, épave), Festin (bols et baguettes géantes), Forge (chaînes et lave), Cosmos (nuages et grues
  en papier), Manoir (escaliers sans fin, mains pâles).
- **Planche 7** : Jardin de glace (piste de glace entre des cerisiers), Mont Fuji (lac gelé, château de glace), Nuit des lanternes (ville en fête), Cratère de l'oni (volcan et
  démon), Palais sous la mer (coraux, squelette de baleine), Voie lactée (route arc-en-ciel entre les étoiles).

### Icônes encore tirées des pastilles

Bateaux, Block Party, Dé à coudre, Gun Game, Hanako, Hide and Seek, Hikabrain, L'imposteur, Kamikakushi, Loup-garou, Peinture, Pictionary, Rush, Téléphone, Shiro, The Towers
et Vol de bannière agrandissent leur petite icône de pastille. Prompt :

> Planche de 1536 x 1024 pixels, fond vert uni #00ff00 : dix-huit icônes en pixel art, six colonnes et trois lignes, chacune centrée dans une case de 256 x 341 pixels, contour
> sombre de deux gros pixels, lumière en haut à gauche, sans ombre au sol ni texte. Dans l'ordre : barque en bois, boule à facettes, seau d'eau, arbalète, porte d'école, loupe, pont de grès,
> masque de théâtre fendu, torii, patte de loup, pinceau rose, crayon, TNT allumée, feuille avec un téléphone, petit château, deux tours, bannière rouge, lanterne.
