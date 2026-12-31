# 0100 - Le travail du serveur ne dépend plus du nombre d'arènes

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0099](0099-cartes-endormies.md)

## Contexte

- Les cartes dorment ([ADR 0099](0099-cartes-endormies.md)), mais les fonctions continuaient de parcourir les 59 arènes. Un tick lisait 100 personnages à
  cliquer, et une fois par seconde un seul tick faisait le travail de toutes les arènes : 5 ms sur l'ordinateur d'essai, à chaque seconde, sans joueur.
- Chaque ligne de fonction reste en mémoire, jouée ou non. Une salle de duel ou une seconde carte recopiait tout le code de son jeu.
- L'objectif reste cinquante jeux ou plus, sans rien retirer.

## Décision

- **Seules les arènes éveillées travaillent.** Le tick et la seconde du serveur ne nomment plus aucune arène. Chacune a ses deux fonctions,
  `arene/<id>_tic` et `arene/<id>_sec`, lues seulement si elle est éveillée. Quand aucune ne l'est, rien n'est lu.
- **Une seconde répartie.** Chaque arène fait son travail de la seconde dans un tick différent, selon son numéro. Avant, toutes le faisaient dans le même.
- **Une marque unique pour qui est au hub** (`mj_hub`), au lieu de vérifier l'absence de 59 marques.
- **Les clics sur les personnages sont annoncés par le jeu** (un progrès caché, `porte`), au lieu d'être cherchés à chaque tick.
- **Le hub se repose sans joueur**, et le titre d'une porte n'est réécrit que si son nombre de joueurs change.
- **Les icônes tournent à la même vitesse avec cinq fois moins d'ordres** : le jeu du joueur dessine lui-même le mouvement entre deux.
- **Un effet de victoire ne lit que son instant.** La grande vague relisait 1 602 ordres à chaque tick pour en jouer quelques-uns.
- **Le droit de voler du hub est vérifié à l'entrée** d'une arène, puis toutes les dix secondes. Qui vole le perd dans la seconde, comme avant.
- **Le code commun est écrit une seule fois** (`tools/minigames/partage.py`). Quand une fonction est la même pour toutes les arènes d'un jeu, au nom près, le
  paquet n'en garde qu'une, qui reçoit ce nom. La construction vérifie qu'en la dépliant on retrouve exactement chaque fonction d'origine.

## Ce qui n'a pas changé

- Les règles, les cartes, les décors, les réparations d'arènes et le paquet de textures. Les six effets de victoire ont été comparés instant par instant : les
  mêmes ordres au même moment.
- Les fonctions que MineControl, les fenêtres et les arènes appellent par leur nom gardent leur place. Un test le vérifie.
- Les réparations d'arènes et les générateurs de BedWars : mesurés, ils coûtent moins de 3 ms par réparation et moins de 1 ms par seconde. Les changer apporterait
  un risque sans gain visible.

## Mesures

Même serveur d'essai sous Windows, de 1 à 2 Go de mémoire, avant (révision 48) et après (révision 49). « Coût réel » est la durée d'un tick quand le serveur les
enchaîne sans attendre, la mesure la plus stable.

| Situation | Mesure | Avant | Après |
|---|---|---|---|
| Serveur vide | Coût réel d'un tick | 0,94 ms | 0,10 ms |
| Serveur vide | Tick P95, P99 | 6,8 / 9,9 ms | 0,4 / 0,4 ms |
| Serveur vide | Mémoire vivante | 522 Mo | 434 Mo |
| Deux joueurs au hub | Coût réel d'un tick | 0,92 ms | 0,29 ms |
| Deux joueurs au hub | Tick P95, P99 | 6,3 / 8,3 ms | 1,1 / 2,9 ms |
| Deux joueurs au hub | Messages envoyés à chaque joueur | 560 par seconde | 136 par seconde |
| Deux au Jump, six au hub | Coût réel d'un tick | 2,15 ms | 0,62 ms |
| Deux au Jump, six au hub | Tick P95, P99 | 10,2 / 13,5 ms | 2,1 / 3,9 ms |
| Trois parties, huit joueurs | Coût réel d'un tick | 2,07 ms | 1,06 ms |
| Trois parties, huit joueurs | Tick P95, P99 | 11,9 / 15,9 ms | 3,6 / 5,2 ms |
| Trois parties, huit joueurs | Mémoire vivante | 681 Mo | 591 Mo |
| Toujours | Lignes de fonctions | 96 829 | 81 594 |

- La mémoire du processus ne change presque pas (de 1,3 à 1,5 Go selon le passage) : Java garde une réserve. C'est la mémoire vivante qui dit ce que le
  serveur utilise vraiment.
- Le processeur, entre 0,4 et 1,6 %, varie plus d'un passage à l'autre qu'entre les deux versions : aucun gain n'est annoncé là-dessus.
- Appeler une fonction partagée ne coûte rien de mesurable : moins de 0,004 ms par appel, comme une fonction ordinaire.

## Conséquences

- Un jeu ou une carte de plus ne coûte plus rien tant que personne n'y joue, ni en calcul, ni en cartes chargées.
- Une nouvelle salle d'un jeu existant ne coûte que ce qui la distingue des autres.
- Une fonction partagée ne s'appelle plus par son ancien nom dans la console : `function minijeux:partage/hikabrain/-/fin {i:"hikabrain"}`.
- Le jeu garde les huit dernières lectures d'une fonction partagée. Au-delà de huit arènes pour un même jeu jouées en même temps, il les relirait : un test
  garde cette limite.
- Un code qui doit tourner sans joueur dans une arène va dans la seconde du serveur, pas dans celle de l'arène.
- Qui regardait Pictionary ou Téléphone dessiné restait à l'entrée, derrière un mur. Il vole maintenant, comme dans les autres jeux.
