# 0101 - Des arènes par centaines, sans changer de numérotation

- **Complète** : [ADR 0099](0099-cartes-endormies.md), [ADR 0100](0100-travail-des-arenes.md)

## Contexte

- Un joueur porte le numéro de son arène (`mj_lieu`) : 1 à 99 pour jouer, 100 et plus pour regarder depuis le balcon. À la centième arène, les deux sens se
  confondaient. Il y en a 59 pour vingt-cinq jeux, et l'objectif est de cinquante jeux et de plusieurs centaines de cartes.
- D'autres calculs supposaient ce même plafond : la fenêtre des cartes, les groupes, rejouer, le menu du fondateur, et la lecture des points par MineControl.
- La place d'une arène dans le monde dépendait de l'ordre de la liste. Ajouter une salle au milieu aurait déplacé toutes les suivantes, sur tous les serveurs.
- Une carte de plus recopiait encore son code, à ses coordonnées près : de 225 à 949 lignes selon le jeu, sur une limite de 100 000.
- Un spectateur lisait une ligne par arène à chaque tick, et le profil une par arène à chaque seconde.

## Décision

- **Le balcon d'une arène a son numéro plus 1 000**, au lieu de 100. Tous les écarts de ce genre sont dans `tools/minigames/numeros.py`, et la construction refuse
  plus de 999 arènes.
- **MineControl comprend les deux numérotations.** Un serveur pas encore mis à jour annonce ses balcons à partir de 101. L'application ne le devine pas : elle lit
  les numéros dans les réglages de chaque arène, une fois par démarrage du serveur. Ce sont ces réglages qui écrivent les numéros dans la console. La liste écrite à
  côté, dans `minecontrol.json`, n'est plus crue : deux arènes inversées dans cette liste auraient échangé leurs points. Lire 59 arènes prend 10 ms, et 999, 140 ms.
- **Une liste d'arènes incomplète est refusée.** Elle doit contenir exactement les arènes que le paquet installé connaît, sinon aucune manche ne compte. Un numéro
  que personne n'a n'est attribué à aucun jeu. Perdre des points est réparable, les donner au mauvais jeu ne l'est pas.
- **La place d'une arène est figée** (`ROW` dans `arenas.py`). Une nouvelle salle s'ajoute à la fin. La construction s'arrête si deux arènes sont trop proches, ou si
  une salle n'a pas de place.
- **Les cartes d'un jeu partagent aussi leur code quand seuls des nombres changent** (`partage.py`). La fonction commune reçoit ces nombres avec le nom de
  l'arène. En la dépliant, on retrouve exactement chaque fonction d'origine : la construction le vérifie, comme avant.
- **Un spectateur ne lit que son arène.** Son balcon et la zone où il vole viennent de la liste des arènes gardée par le serveur.
- **Le temps de jeu est compté par l'arène elle-même**, donc seulement quand elle est éveillée.

## Ce qui n'a pas changé

- Les règles, les cartes, les décors, les places des 59 arènes et le paquet de textures. Aucun record, classement, profil ou succès n'est touché.
- La limite de 100 000 lignes de fonctions reste dans les tests.

## Mesures

Même serveur d'essai sous Windows, de 1 à 2 Go de mémoire, dans la même séance pour les révisions 49 et 50. Le paquet de 400 arènes est un faux, fait de copies de
quatre cartes existantes et mesuré juste avant les deux derniers points de la décision.

| Situation | Mesure | Révision 49 | Révision 50 | 400 arènes |
|---|---|---|---|---|
| Serveur vide | Coût réel d'un tick | 0,07 ms | 0,07 ms | 0,10 ms |
| Serveur vide | Mémoire vivante | 438 Mo | 425 Mo | 593 Mo |
| Deux joueurs au hub | Coût réel d'un tick | 0,23 ms | 0,19 ms | 0,29 ms |
| Deux au Jump, six au hub | Coût réel d'un tick | 0,42 ms | 0,44 ms | 0,70 ms |
| Deux au Jump, six au hub | Tick P99 | 2,1 ms | 2,1 ms | 2,8 ms |
| Trois parties, huit joueurs | Mémoire vivante | 595 Mo | 578 Mo | 756 Mo |
| Toujours | Lignes de fonctions | 81 594 | 73 274 | 157 096 |

| Une carte de plus | Lignes avant | Lignes après |
|---|---|---|
| Dropper | 268 | 141 |
| Jump | 225 | 99 |
| Course en élytres | 515 | 412 |
| Rush | 949 | 523 |

- La vitesse ne change pas entre les deux révisions, aux variations de l'ordinateur près. Le gain est en mémoire et en place pour la suite.
- Une arène de plus prend environ 0,5 Mo de mémoire vivante au repos.

## Conséquences

- Un ancien serveur se met à jour comme d'habitude, et rien n'est à redessiner.
- Dans la console, qui regarde une partie de Murder a maintenant le numéro 1005 au lieu de 105.
- Au-delà de huit arènes, un jeu a une deuxième copie de son code commun, pour rester dans ce que le jeu garde en mémoire
  ([ADR 0100](0100-travail-des-arenes.md)).
- **Les prochaines limites**, dans l'ordre où elles se présenteront :
  - la fenêtre du fondateur montre 27 jeux ;
  - le hub et la boussole ont 36 places, dont 25 prises ;
  - la fenêtre d'un jeu montre six cartes ;
  - les 100 000 lignes des tests seraient atteintes vers 160 à 170 arènes, avec des cartes comme celles d'aujourd'hui. Le serveur d'essai a tenu 157 000 lignes, donc
    cette limite pourra être revue, mesures à l'appui.
- La construction s'arrête avec un message si l'une des trois premières est dépassée.
