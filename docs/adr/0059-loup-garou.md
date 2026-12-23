# 0059 - Loup-garou

## Contexte

Le Loup-garou est le sixième mini-jeu ([ADR 0053](0053-mini-jeux.md)). C'est un jeu
de parole : la nuit, des rôles secrets agissent ; le jour, on débat et on vote. Il
doit se jouer sans fenêtre à remplir ni commande à apprendre, et ne rien trahir à
l'écran. Comme pour Murder ([ADR 0058](0058-murder.md)), aucun plugin de plus.

## Décision

BattleArena garde l'entrée, l'attente, le compte à rebours et la sortie. Notre
datapack porte les règles, écrites par `tools/minigames/loup.py`. Une partie est une
horloge qui passe d'un moment au suivant :

1. **Cartes** (14 s) : chacun lit son rôle, assis autour du feu.
2. **Nuit** : Cupidon la première fois (25 s), puis les loups et la voyante (35 s),
   puis la sorcière (25 s). Ceux qui dorment sont chez eux, écran noir.
3. **Aube** (8 s) : les morts et leur rôle sont annoncés.
4. **Débat** (2 min), écourté dès que la majorité se dit prête.
5. **Vote** (30 s) : une égalité n'élimine personne, et le vote blanc existe.

Un moment se termine en 3 secondes dès que tout le monde a choisi. Le chasseur a
20 secondes pour tirer quand il meurt.

- **Rôles** : un loup pour quatre joueurs, une voyante et une sorcière dans toutes
  les parties, un chasseur dès 8 joueurs, Cupidon dès 10 et la petite fille dès 12.
  Personne n'est loup deux fois avant que les autres aient eu leur tour.
- **Désaccord des loups** : le plus demandé est choisi ; à égalité, le hasard décide.
- **Fin** : le village gagne sans loups, les loups gagnent dès qu'ils sont aussi
  nombreux que les autres. Un loup et un villageois amoureux gagnent s'ils restent
  seuls : ce cas est vérifié en premier.
- **Départ d'un joueur** : son rôle est annoncé. Son amoureux ne meurt pas.
- **Visite** : à moins de 6 joueurs, le hameau se découvre. Une partie commence dès
  que le sixième entre.
- **Retardataires et morts** : ils suivent la partie en spectateurs et lisent les
  loups.

### Choix et messages

Les listes sont des menus coffres de zMenu avec les têtes des joueurs. Le datapack
donne les noms au moment d'ouvrir : chacun ne voit que ceux qu'il peut choisir. Un
clic envoie seulement un numéro, que le datapack vérifie. Un menu oublié se ferme à
la fin de son moment. Au vote, il suffit de regarder un joueur et de cliquer.

Les loups se parlent avec `/loup`. Le texte passe par un stockage que le datapack
répète, jamais par une commande : un message avec des guillemets doubles est refusé.

### Hameau

`tools/minigames/hameau.py` dessine vingt maisons, un feu, vingt coussins, un
sanctuaire dans les bambous et un étang. La construction s'arrête si une place est
inaccessible ou si un coin est sombre. Le ciel passe vraiment de la nuit au jour.

### Scores

Tout le camp gagnant est premier, même ses morts : 3 points. Les autres n'en ont
pas. Une visite ne compte pas.

### Mise à jour

La carte change, donc le hub et les arènes sont redessinés. Les records du Jump
restent. Le pack de textures change aussi (écran noir et icône) : il doit être sur
`main` avant la mise à jour des serveurs.

## Limites

- Le jeu ne coupe ni les micros ni le chat ordinaire. Sur Discord, tout le monde se
  tait la nuit, et les morts jusqu'à la fin.
- Les arènes partagent le même ciel : une autre partie en cours voit le jour se
  lever. Le hub garde le sien.
- Les règles ont été vérifiées sur un vrai serveur avec des robots, jusqu'à
  20 joueurs. L'équilibre et le confort restent à valider en jeu.
