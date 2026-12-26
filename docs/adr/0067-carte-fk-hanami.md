# 0067 - Hanami, les cinq jardins : une carte Fallen Kingdom livrée avec MineControl

- **Complète** : [ADR 0042](0042-fallen-kingdom.md) et le catalogue des cartes

## Contexte

Les cartes du catalogue viennent des sites de leurs auteurs. Peu ont cinq bases, aucune n'existe à la
fois en 1.8 et dans les versions récentes, et les places des coffres à crocheter sont à inventer. Il
fallait une carte à nous, dans l'esprit japonais du reste de l'application.

## Décision

- **Une carte originale**, dessinée par un programme (`tools/fkmap`). L'île a la forme d'une fleur de
  cerisier : cinq pétales, cinq camps, le grand arbre Sakura au centre. Les cinq jardins sortent du même
  plan, tourné cinq fois : distances, mines, gouffres et coffres sont comparables pour toutes les équipes.
- **Un dessin, deux mondes.** Chaque bloc a deux noms, un pour Minecraft 1.8 et un pour 1.20 et plus
  récent. Le fichier livré (6 Mo) est compressé et n'est pas un monde. `services/fk_hanami.py` écrit le
  monde de la bonne version en quelques secondes. De 1.9 à 1.19, la carte est refusée : elle n'y a pas été
  essayée.
- **Montrée en premier, jamais installée d'office.** Il faut cliquer sur « Installer ». Les cartes des
  autres auteurs restent proposées dessous.
- **Rien à confirmer après l'installation** : la bordure (1 000 blocs) et les camps (rayon 15) sont connus.
  Chaque équipe reçoit le camp de sa couleur, sinon le plus éloigné des autres.
- **Des grottes sur plusieurs étages.** Un premier essai mettait tout au même niveau, sous de grandes
  voûtes. Les cavités viennent maintenant d'un bruit en trois dimensions, comme dans une grotte
  naturelle : salles, galeries et balcons entre les couches 6 et 62, reliés entre eux. On ne pose pas de
  blocs dans une grotte de FK, donc partout où l'on peut tomber, une marche ou une cascade permet de
  remonter.
- **Des grottes larges, aussi sous les camps.** Le réseau a été agrandi de moitié après les retours de jeu :
  chaque passage du bruit est élargi de deux blocs et l'étage des diamants est plus ouvert. Sous un camp,
  la roche reste pleine de la couche 43 au sol, pour la salle des coffres ; les grottes sont dessous et
  chaque équipe creuse pour les rejoindre. Le plugin protège une base jusqu'à 40 blocs sous son centre :
  un adversaire venu par les grottes ne peut pas creuser vers les coffres. La fabrication vérifie
  l'épaisseur de roche et l'accès à ces grottes.
- **Des minerais que l'on peut prendre.** Les filons visibles sont posés là où un joueur passe, au sol ou
  à hauteur de bras, un peu plus souvent qu'en survie. Les diamants sont en bas (couches 5 à 22), un peu plus de 500 blocs visibles par jardin. Chaque
  jardin montre le même nombre de minerais de chaque sorte.
- **Un Nether à nous, petit et fermé.** On y va pour les blazes et les verrues, pas pour explorer. Une
  grotte en forme de fleur, large d'environ 125 blocs, est prise dans la bedrock (`tools/fkmap/nether.py`,
  livrée dans `hanami_nether.xz`). Cinq temples à un spawner et cinq jardins de verrues : une équipe
  arrivée la première ne peut pas tout prendre. Rien n'y brûle, car les blazes mettent le feu. Le biome est
  choisi pour qu'aucun monstre n'y apparaisse de lui-même. Le monde est écrit dans `DIM-1` ;
  Paper le range à sa place au premier démarrage (essayé en 1.8.8, 1.21.1 et 26.1.2).
- **Peu de blazes à la fois.** Avec les réglages de Minecraft, un temple à deux spawners en comptait 16
  après 70 secondes, et le nombre montait encore : ils s'envolent hors de la zone comptée (4 blocs). L'unique
  spawner compte à 16 blocs, s'arrête à 3 et en sort 2 par 2 : 3 blazes mesurés en 1.8.8, 4 en 26.1.2.
- **Un enclos par camp**, avec un spawner à vaches et un à poules, hors de la base mais tout près.
- **Pas de monstres à l'ombre des arbres en plein jour.** Les érables, les glycines et les ginkgos ont une
  couronne en laine, qui arrête la lumière : des monstres pouvaient apparaître dessous à midi, à près de
  12 000 endroits. Quelques colonnes de ces couronnes sont en verre de la même couleur, et la pagode et le
  château ont plus de lanternes. Il reste moins de 500 endroits isolés, contre des troncs.
- **48 emplacements de coffres**, chacun avec un coffre vide et un point d'où on le vise. L'application y
  téléporte le maître du jeu et propose un nom accepté par le plugin.
- **La fabrication refuse une carte défectueuse** : coffre que l'on ne peut pas atteindre à pied depuis
  un camp ou dont on ne peut pas revenir, chemin ou galerie de mine que l'on ne peut pas suivre dans les
  deux sens, sable ou eau qui tomberait, plante sans sol, bois près de la lave, arrivée sous un toit,
  escalier ou rampe en colimaçon bouché par un dessin posé après lui.

## Conséquences

- La carte se corrige dans `tools/fkmap`, puis se refabrique. Les mondes déjà installés ne changent pas.
- « Reprendre la carte d'origine » garde la bordure et les bases, pour toutes les cartes.
- Le nom du monde commence par `FK_hanami_` : c'est à cela que l'application la reconnaît. Renommer ce
  dossier cache la liste des emplacements, sans rien casser d'autre.
- Le lancement, la pose des bases et les coffres ont été essayés avec des robots. L'équilibre reste à
  valider avec de vrais joueurs.
