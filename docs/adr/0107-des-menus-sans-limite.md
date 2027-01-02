# 0107 - Des menus sans limite pour Hanami

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0073](0073-menu-du-fondateur.md), [ADR 0085](0085-grande-place-du-hub.md),
  [ADR 0101](0101-des-arenes-par-centaines.md), [ADR 0106](0106-generateur-range-par-jeu.md)

## Contexte

- La boussole montrait tous les jeux dans une seule fenêtre : il n'y restait que trois places, pour une seule catégorie.
- Le hub avait 28 places, la fenêtre du fondateur et le profil 27 jeux, la fenêtre d'un jeu 6 cartes. Un jeu de trop arrêtait la construction.
- Les icônes seules demandaient de passer la souris sur chaque jeu pour lire son nom.
- Le hub parcourait tous les jeux chaque seconde, même quand personne ne jouait.

## Décision

- **Des onglets qui ne bougent pas** : l'accueil, puis une page par catégorie. Huit jeux par page, avec leur nom. Une catégorie sans jeu n'a ni onglet, ni guide.
- **L'accueil ne montre que ce qui sert** : les parties qui attendent (d'abord celles où il manque le moins de joueurs), les joueurs connectés, les favoris, les derniers
  jeux. Une section vide n'apparaît pas. Un nouveau joueur y trouve des jeux à découvrir.
- **Un clic vérifie à nouveau** : l'état affiché peut dater de quelques secondes. Le clic relit l'arène : partie finie, complète, joueur parti, place pour tout le groupe.
- **Rejoindre un joueur mène à son arène exacte**, pas seulement à son jeu. Un jeu qui n'accepte pas de retardataire propose de regarder.
- **Le hasard** ne tire que parmi les jeux où le groupe entier peut entrer.
- **Favoris et derniers jeux** sont gardés dans le monde, par le numéro du joueur (`minijeux:joueurs`) : dix et cinq au plus. Touche F pour les favoris, car Maj + clic joue déjà.
- **« Retour » revient à la dernière page vue**, la boussole ouvre toujours l'accueil. Retour, accueil et flèches sont au même endroit partout.
- **Des cartes par pages de six**, le profil et le fondateur par pages de 27.
- **Cinq guides et cinq vitrines** sur la place. Aucun portail n'a bougé. Un jeu sans place libre au hub n'a pas de portail : son guide, sa vitrine et la boussole y mènent.

## Comment

- Un seul déclencheur, `mj_menu`. Sa valeur dit la page, ou le geste et ce qu'il vise. Elle est relue par le jeu de données : personne ne gagne un droit en la tapant.
- **Chaque joueur a un numéro à lui, `mj_num`**, écrit une seule fois. L'ancien, `mj_id`, servait aussi à Hide and Seek, qui le redonnait à partir de 1 à chaque partie, et
  Hanako écrasait son compteur. Deux joueurs pouvaient alors avoir le même : gênant pour les invitations d'un groupe, inacceptable pour des favoris. Les robots l'ont trouvé.
- **Un groupe entre en entier ou pas du tout** dans un jeu aux places comptées (`places.py`), et ses places sont prises au même tick, dans les duels aussi : personne ne
  peut se glisser entre le chef et ses amis. Une soirée répartit toujours les joueurs un par un.
- Les numéros des pages viennent tous de `moteur/numeros.py` : 199 pages de cartes par jeu, et la construction s'arrête si deux ordres ont le même numéro.
- Les fenêtres sont écrites par `lobby/catalogue.py` et dessinées par `rendu/feuilles.py`, à partir de la liste des jeux. Rien n'est à placer à la main.
- L'état des parties se lit **quand quelqu'un ouvre une fenêtre**, à partir des seules arènes éveillées. Les titres des portails, la barre du haut et les guides suivent aussi ces
  arènes : plus rien dans le hub ne parcourt tous les jeux chaque seconde.
- Les ordres du fondateur se comptent par milliers : 999 arènes au plus, comme le reste.
- zMenu garde les arguments de la fenêtre d'avant : ceux qui disent si une case existe sont toujours donnés.

## Mesures

Le même serveur d'essai, le même Java, 20 robots, chaque archive deux fois, dans un ordre alterné. Les jeux au-delà de 25 sont des copies d'essai (`tools/dev/catalogue.py`).
Temps moyen d'un tick, en millisecondes, sur 50 possibles :

| | 25 jeux, avant | après | 50 jeux, avant | après | 100 jeux, avant | après |
|---|---|---|---|---|---|---|
| Personne | 0,3 | 0,6 | 0,3 | 0,6 | 0,4 | 0,3 |
| 20 joueurs au hub | 1,9 | 2,2 | 2,5 | 2,1 | 3,7 | 2,1 |
| Les mêmes, 10 arènes éveillées | 2,4 | 2,7 | 2,9 | 2,6 | 4,8 | 2,6 |
| Les mêmes, 40 fenêtres ouvertes par seconde | 3,1 | 3,3 | 3,2 | 3,2 | 4,9 | 3,1 |
| Tick le plus long (P99), 20 joueurs au hub | 13 | 17 | 19 | 17 | 33 | 17 |
| Commandes du hub par seconde, tout dort | 80 | 40 | 130 | 40 à 49 | 230 | 40 à 46 |
| Commandes du hub par seconde, 10 arènes éveillées | 80 | 151 | 130 | 151 | 230 | 151 |
| Commandes pour ouvrir la boussole | 136 | 781 | 236 | 781 | 436 | 781 |
| Mémoire du processus (Mio) | 1 505 | 1 518 | 1 507 | 1 542 | 1 514 | 1 570 |
| Lignes de fonctions | 73 557 | 74 439 | 78 992 | 79 774 | 89 742 | 90 372 |
| Pack de textures (Mo) | 2,91 | 2,96 | 2,97 | 3,04 | 3,09 | 3,20 |

- Les écarts de moins d'une demi-milliseconde ne veulent rien dire : la même archive varie d'autant d'un passage à l'autre.
- Le coût ne dépend plus du nombre de jeux, seulement du nombre d'arènes éveillées et de joueurs. À 25 jeux, le nouveau menu n'est pas plus rapide que l'ancien.
- L'accueil demande plus de commandes, car il cherche qui joue où. Il ne travaille qu'à son ouverture.
- Avec 50 jeux : 9 pages. Avec 100 : 15. Une catégorie de 38 jeux, une catégorie vide et un jeu de 15 cartes ont été construits aussi.

## Limites qui restent

- **100 000 lignes de fonctions.** Les jeux d'essai n'ont presque pas de règles, donc ne pèsent presque rien. Un vrai jeu en demande 2 400 en moyenne, 1 700 pour celui du milieu. La limite
  arriverait vers 35 à 39 vrais jeux, avant les 50. Elle est la nôtre, pas celle de Minecraft : un serveur d'essai a tenu 157 000 lignes
  ([ADR 0101](0101-des-arenes-par-centaines.md)). La relever est une décision à prendre quand on en approchera, après une mesure de la mémoire.
- **3,5 Mo de pack** (5 Mo depuis l'[ADR 0108](0108-des-fenetres-en-morceaux.md)). Les menus prennent peu. Les sons d'un jeu d'horreur pèsent à eux seuls 1,6 Mo.
- Le moteur regarde encore chaque arène à chaque tick quand une au moins est éveillée. C'est plus ancien que ces menus et mesuré avec le reste.
- Sur un serveur en mode hors ligne, la tête de chaque joueur est demandée à Mojang à l'ouverture de l'accueil, sans ralentir le jeu. Un compte vérifié a déjà la sienne.

## Écarté

- **Des onglets qui défilent, ou une fenêtre de recherche** : plus de gestes pour aller au même endroit.
- **Une nouvelle île au hub, ou des portails déplacés** : les habitués perdraient leurs repères.
- **Rafraîchir les fenêtres ouvertes chaque seconde** : cela coûterait sans cesse, pour une information que le clic vérifie de toute façon.
- **Maj + clic pour les favoris** : ce geste joue déjà.

## Mise à jour du 2 janvier 2027 : voir le jeu avant d'y jouer

La fenêtre d'un jeu à une seule carte, avec son illustration et ses règles, ne se voyait qu'à sa porte. Depuis la boussole, on entrait dans la partie sans la voir.

- **Le clic gauche ouvre la fenêtre du jeu, Maj + clic gauche joue.** Les parties qui attendent (« En ce moment »), les amis et le hasard gardent leur accès direct.
- **Le raccourci ne choisit jamais à la place du joueur.** Pour un jeu à plusieurs cartes ou plusieurs tailles d'équipes, il mène au seul endroit où des joueurs attendent,
  s'il reste de la place pour tout le groupe. Personne, ou plusieurs endroits : la fenêtre s'ouvre.
- **Ouvrir une fenêtre ne réveille aucune carte** ([ADR 0099](0099-cartes-endormies.md)). Un robot ouvre les 25 à la suite : aucune arène éveillée, aucun morceau chargé.
