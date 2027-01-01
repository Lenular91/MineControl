# 0098 - L'imposteur sur un navire volant

- **Complète** : [ADR 0093](0093-l-imposteur.md), dont il remplace la carte, les tâches et les sabotages

## Contexte

- Le palais de la première version était trop simple : des salles peu décorées, des tâches trop courtes, des panneaux ordinaires.
- Le plaisir de ces jeux vient de gestes précis (brancher, viser, attendre, faire semblant devant les autres), d'alertes qui font courir tout
  le monde, et de moyens de savoir qui était où. Il en manquait beaucoup.
- Rien ne doit venir d'un jeu existant : ni ses images, ni ses sons, ni le plan de sa carte.

## Décision

- **Un navire, le Dragon volant.** Quinze salles sur le pont d'un bateau japonais au-dessus des nuages, reliées par de larges couloirs, chacune
  avec son usage, sa couleur et son enseigne. La construction s'arrête si un joueur ne peut pas marcher partout.
- **Des meubles en 3D** (`mobilier.py`), dessinés pour le jeu : moteurs, cœur de dragon, barre, baignoires, établis. Ils sont posés à l'arrivée du premier
  joueur et retirés à la sortie du dernier : un navire vide ne coûte rien.
- **Seize tâches, cinq par joueur** : une commune à tous, une longue et trois courtes. Les longues se font en plusieurs salles. Cinq façons de les faire :
  une fenêtre dessinée, une jauge qui se remplit tant qu'on reste, une aiguille à arrêter, une barre à tenir, des cristaux à rejouer.
- **Une liste à droite de l'écran pour chacun.** Le jeu n'affiche qu'un tableau par équipe : chaque joueur est donc seul dans l'équipe de sa couleur.
- **Des preuves.** L'examen des talismans et les restes largués derrière le navire se voient de tous, et ne se produisent jamais pour l'imposteur. Lancer
  une fusée non plus : il l'entend, mais rien ne part.
- **Quatre sabotages et des portes**, un à la fois : lanternes, messages, et deux alertes de 45 secondes qui se réparent à deux endroits.
  Une réunion arrête tout.
- **Des passages sous le pont.** Un paravent doré mène dans une petite cabine d'où l'on choisit sa sortie. On y lit combien de joueurs attendent dehors.
- **Des miroirs pour surveiller.** Qui regarde laisse son corps devant le miroir : il peut y être frappé, et l'œil du miroir s'allume dans la pièce surveillée.
- **Votes secrets jusqu'au verdict**, puis montrés par des points de couleur. Le joueur exilé marche sur la planche sous les yeux de tous, et une phrase
  dit s'il était l'imposteur.

## Conséquences

- La partie dure jusqu'à quinze minutes, sans compter les réunions.
- Le pack de textures dépasse 2,5 Mo : la limite annoncée passe à 3,5 Mo.
- Le palais n'existe plus. Un serveur existant reçoit le navire à la mise à jour, à la même place.
- La visite libre reste ouverte à moins de quatre joueurs, avec toutes les tâches et tous les passages.

## Retours des premières parties (révision 53)

- **Aucun meuble dans un mur.** `navire.check()` mesure la part de chaque modèle 3D cachée dans un bloc plein, et arrête la construction au-delà de 8 %
  (14 % pour les panneaux accrochés au mur).
- **Des images propres à chaque joueur.** zMenu garde en mémoire un objet dont ni le nom, ni la matière, ni la description ne change, même si son
  `item-model` contient une variable : l'image était perdue. `fenetres.alive()` glisse la variable dans le nom, dans une balise invisible.
- **Une consigne en clair** dans le titre de chaque fenêtre et au survol de ses images.
- **La liste à droite seulement pendant la partie.** Minecraft montre la liste d'une couleur à tous ceux dont l'équipe porte cette couleur, dans tout le serveur :
  le titre du fondateur et les équipes de BedWars compris. Les listes sont donc affichées à l'arrivée dans la partie et retirées à la fin. Il reste une limite :
  pendant une partie, un joueur d'un autre jeu dont l'équipe a la couleur d'un kimono porté voit encore cette liste.
