# 0105 - Des robots qui jouent aux mini-jeux

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0099](0099-cartes-endormies.md), [ADR 0100](0100-travail-des-arenes.md),
  [ADR 0101](0101-des-arenes-par-centaines.md)

## Contexte

- Le serveur de mini-jeux compte 25 jeux et 59 arènes. Les tests du backend lisent les fonctions livrées, mais ne les exécutent pas : seul un vrai serveur dit si une
  partie se termine.
- Chaque nouveau jeu était essayé avec un petit programme jeté ensuite. Rien ne rejouait les anciens jeux après un changement commun à tous.
- Certaines situations n'arrivent presque jamais entre amis : deux équipes qui marquent au même instant, tout le monde qui abandonne, une panne en pleine partie.

## Décision

- **De vrais clients, sans écran** (`tools/robots/`). Un robot parle le protocole de Minecraft : il entre, clique, marche, frappe, écrit, quitte. Aucune
  dépendance n'est ajoutée. Les numéros des paquets sont lus dans le serveur lui-même.
- **Un serveur d'essai, jamais un vrai.** Le dossier de données est obligatoire, et les dossiers habituels sont refusés. Le serveur n'écoute que sur cette machine.
  Il est créé, mis à jour, démarré et arrêté par MineControl, comme chez un utilisateur.
- **Une fiche par jeu, pas par carte.** Elle dit comment gagner, comment finir à égalité et ce qui se passe quand le temps est écoulé. Les lieux sont lus dans les
  fonctions livrées : une nouvelle carte n'a besoin de rien.
- **Des situations communes à tous**, qui ne connaissent aucune règle : abandon, connexion coupée, visiteur, revanche, groupe, carte remise en état, sommeil, triche. Un nouveau jeu les
  a toutes dès qu'il a sa fiche.
- **Un robot est placé là où un joueur aurait marché, puis le dernier geste est réel** : il plonge, casse le lit, frappe, tire. Les parcours entiers ne sont pas
  joués. Le contrôle des chemins reste celui de chaque carte.
- **Ce que le jeu dit est comparé à ce que MineControl compte** : rang, manche, profil, série, succès, record, et tout ce que porte le joueur en revenant.
- **Un jeu sans fiche fait échouer les tests du backend** (`test_minigames_robots.py`). La campagne elle-même ne tourne pas sur GitHub : elle demande un serveur.

| Commande | Rôle |
|---|---|
| `campaign.py` | Toutes les arènes, toutes les situations |
| `soak.py` | Des parties au hasard pendant des heures, avec un relevé de la mémoire à chaque repos |
| `perf.py` | La durée d'un tick avec 0 à 50 joueurs, à chaque niveau de diagnostic |
| `crash.py` | Java tué en pleine partie, puis le redémarrage |

## Ce que la première campagne a trouvé

Chaque défaut a été reproduit sur le serveur d'essai, corrigé (révision 52), couvert par un test, puis rejoué.

| Jeux | Défaut |
|---|---|
| The Towers, Shiro, Hikabrain | Dernier point marqué par les deux équipes au même instant : la première équipe gagnait toujours. Le prochain point décide |
| BedWars, Rush | Les deux derniers éliminés ensemble : l'un des deux gagnait. C'est une égalité |
| Jump, Dropper, bateaux, élytres | Même temps, places différentes. Même place désormais |
| Murder | Le tueur et le dernier innocent meurent ensemble : la partie ne finissait jamais |
| Pictionary | Aucun mot trouvé : tout le monde était premier. Personne ne gagne |
| Spleef, TNT Run | Arène annoncée libre cinq secondes avant de l'être |
| Hanako, Kamikakushi | Après un abandon général, les joueurs suivants étaient renvoyés au hub neuf secondes plus tard |
| Hanako | Quitter puis revenir effaçait la capture : on sortait du cachot, et un joueur éliminé rejouait. Il comptait aussi deux fois dans l'équipe |
| Course en élytres | Avec une connexion lente, un joueur ramené à un anneau l'était de nouveau à chaque tick et ne pouvait plus ouvrir ses ailes |
| Tous | Après `/rejouer`, `/hub` pouvait ramener dans l'arène |
| Tous | Après une panne du serveur en pleine partie, un joueur revenu au hub passait encore pour un joueur de l'arène, et gardait la force d'attaque que le plugin des arènes donne |

Le défaut des jeux d'horreur vient d'une règle constatée sur Paper 26.1.2 : `schedule function` et `schedule clear` appartiennent au monde où la commande
est lancée. Un report prévu dans le monde des arènes ne s'annule pas depuis le monde principal. Le fabricant du paquet fait désormais prévoir
et annuler dans le même monde, pour tous les jeux.

Le défaut des élytres vient d'une autre règle de Paper : après une téléportation, le joueur est « au sol » pour le serveur tant que son jeu n'a pas répondu. La course
y voyait un atterrissage et le ramenait encore, avec une nouvelle téléportation à attendre. Un robot à la connexion ralentie l'a montré :

| Délai de la connexion | Retours en 3 secondes, avant | Après | Ailes rouvertes, avant | Après |
|---|---|---|---|---|
| 0 et 30 ms | 1 à 2 | 0 | oui | oui |
| 60 et 100 ms | 61 | 0 à 1 | non | en 0,3 s |
| 200 ms | 61 | 1 | non | en 0,3 s |

Un joueur qui vient d'être ramené a donc une seconde avant que le sol compte. Les autres jeux qui lisent « au sol » ne le font que sous une certaine hauteur, plus
bas que l'endroit où ils ramènent : ils ne peuvent pas tourner en rond.

Les robots ont aussi trouvé un défaut dans MineControl : la page de diagnostic avancée ne donnait plus les arènes dès que quatre étaient éveillées, ni les réveils à
partir du troisième (ADR 0104). Elle continuait aussi à interroger un serveur en train de s'arrêter, ce qui remplissait son journal
d'erreurs : quatre arrêts de suite n'en laissent plus aucune.

## Mesures

Serveur d'essai sous Windows, Paper 26.1.2, 2 Go de mémoire. Les robots courent, sautent et frappent dans de vraies parties. Pour chaque ligne, la médiane de quatre
mesures de 15 secondes, les trois niveaux de diagnostic à tour de rôle. Un tick doit tenir en 50 ms.

| Joueurs | Tick moyen, diagnostic coupé | Essentiel | Avancé, page ouverte | P99, diagnostic coupé | Processeur de Java |
|---|---|---|---|---|---|
| 0 | 0,13 ms | 0,14 ms | 0,13 ms | 0,3 ms | 3 % d'un cœur |
| 10 | 0,93 ms | 0,93 ms | 0,95 ms | 3,6 ms | 10 à 18 % |
| 25 | 2,26 ms | 2,24 ms | 2,24 ms | 8,4 ms | 36 à 39 % |
| 50 | 6,12 ms | 6,49 ms | 5,94 ms | 24,1 ms | 113 à 134 % |

- Le diagnostic n'a pas de coût visible : l'écart entre les niveaux n'est pas dans l'ordre attendu, c'est le bruit de la mesure.
- MineControl lui-même prend moins de 1 % d'un cœur.

**Parties enchaînées.** 697 parties au hasard en 43 minutes, huit à la fois, une sur cinq quittée en route. Toutes les cinq minutes, tout le monde sort, les arènes s'endorment
et Java nettoie sa mémoire.

| Relevé, au repos | Après 122 parties | Après 697 parties |
|---|---|---|
| Zones chargées (le hub seul) | 625 | 625 |
| Entités des arènes | 109 | 109 |
| Fils et fichiers ouverts par Java | 145 et 2 192 | 142 et 2 195 |
| Mémoire de MineControl | 154 Mo | 158 Mo |
| Mémoire de Java après nettoyage | 641 Mo | 703 Mo |

Les 62 Mo de hausse ont été cherchés à part, en comptant les objets que Java garde après un nettoyage complet :

| Ce qui est joué, puis tout le monde sort | Mémoire gardée en plus |
|---|---|
| 480 visiteurs jamais vus, sans jouer | 0,4 Mo, puis 2,1 Mo pour 480 autres |
| 72 parties, toujours les mêmes joueurs | 0,6 Mo |
| 72 parties, des joueurs jamais vus à chaque fois | 3 Mo |

Les mêmes joueurs ne font donc presque pas monter la mémoire. Un nouveau joueur laisse un peu de place prise, entre autres par ses scores. Dans l'essai de 43 minutes, chaque
robot était un nouveau joueur, soit environ 2 000 noms : cela explique une partie de la hausse, à peu près la moitié. L'autre moitié n'a pas été isolée. La hausse
ralentissait d'un relevé à l'autre (16, 12, 16, 11, puis 7 Mo).

Trois parties sur 697 ont un problème, toutes sur la même carte de la course en élytres (`elytres_m5`) : sous cette charge, le robot n'a pas vu un anneau. La carte n'y est
pour rien : douze autres parties à la fois donnent le même échec sur trois cartes. Deux causes, corrigées : le défaut des élytres ci-dessus, et un robot qui bougeait avant
d'avoir reçu sa téléportation.

**Combien de mémoire faut-il ?** Les grandes cartes d'élytres coûtent cher : chaque joueur qui vole charge la carte autour de lui. Avec seize parties à la fois, dont quatre sur ces
cartes, un serveur limité à 2 Go manque de mémoire et s'arrête. Mesuré ensuite sur un serveur neuf, après un nettoyage complet de Java :

| Situation | Chunks chargés | Mémoire gardée par Java |
|---|---|---|
| Personne, hub seul | 306 à 625 | 404 à 433 Mo |
| 3 parties et 4 à 7 joueurs, dont une grande carte d'élytres | 2 900 à 4 100 | 580 à 660 Mo |
| 16 parties, dont 4 grandes cartes d'élytres | 28 400 | 2 200 Mo |
| Tout le monde sorti ensuite, cartes endormies | 625 | 505 Mo |

Les chunks sont tous rendus : ce n'est pas une fuite. 2 Go suffisent largement pour une soirée entre amis. Pour une trentaine de joueurs dans une dizaine de jeux à la fois,
donner au moins 4 Go.

**Panne en pleine partie.** Java est tué pendant une partie de chacun des 25 jeux. Le serveur est rendu en 16 secondes environ. Chaque joueur revient au hub, sans rien de la partie, et
une partie entière est jouée ensuite dans la même arène.

## Limites

- Les robots mesurent des règles, pas un plaisir de jeu : le combat, les vents, les sons et la difficulté demandent de vrais joueurs.
- Les parcours entiers ne sont pas joués par la campagne, puisque les robots sont placés près du but.
- Les mesures viennent d'une seule machine sous Windows. Celles de la machine Linux restent à faire.
- Les parties enchaînées ont duré 43 minutes. Une soirée de plusieurs heures reste à essayer (`soak.py --minutes 240`).
