# Les robots qui jouent aux mini-jeux

De vrais clients Minecraft, sans écran : ils se connectent au serveur, cliquent dans les fenêtres, marchent, frappent, tombent, quittent.
MineControl lance le serveur comme d'habitude. Les robots vérifient ce que disent le jeu, la console et MineControl
([ADR 0105](../../docs/adr/0105-des-robots-pour-les-mini-jeux.md)).

## Avant de commencer

- Un profil d'essai, avec un serveur de mini-jeux déjà créé dans MineControl. Les dossiers habituels sont refusés : les robots ne touchent
  jamais un serveur où quelqu'un joue.
- Le serveur d'essai passe en mode hors ligne, n'écoute que sur cette machine et accepte 60 joueurs. MineControl le met à jour
  avec les mini-jeux du dépôt.
- `backend/.venv` : rien d'autre à installer.

```bash
backend/.venv/Scripts/python -X utf8 tools/robots/campaign.py --data C:/essais/profil --server <identifiant>
```

Sous Linux : `backend/.venv/bin/python`.

## Les commandes

| Commande | Ce qu'elle fait | Durée |
|---|---|---|
| `campaign.py` | Toutes les arènes, toutes les situations. Écrit `robots-report.md` et `.json` | environ 30 minutes |
| `campaign.py --arenas rush,rush_s2 --what win,cut` | Une partie seulement | environ une minute |
| `campaign.py --plan` | Dit ce qui serait joué, sans serveur | quelques secondes |
| `soak.py --minutes 180` | Des parties au hasard pendant des heures, et la mémoire à chaque repos | au choix |
| `perf.py --players 0,10,25,50` | La durée d'un tick et le processeur, diagnostic coupé, essentiel, avancé | environ 20 minutes |
| `menus.py` | Les fenêtres de la boussole : onglets, favoris, parties en attente, rejoindre un ami, hasard, guides, ordres inventés | environ 4 minutes |
| `menus_cost.py avant=a.zip après=b.zip` | Ce que coûtent le hub et les menus de plusieurs archives, tour à tour sur le même serveur | 1 minute et demie par archive et par tour |
| `crash.py` | Tue le serveur d'essai en pleine partie, dans un jeu de chaque, puis vérifie le redémarrage | environ 10 minutes |

Avec `--attach`, les robots prennent un serveur qu'une autre commande garde ouvert.

## Ce qui est vérifié

Dans chaque jeu : la victoire (`win`), l'égalité ou la fin au même instant (`both`), la fin du temps (`late`), et les fins qui n'existent que
là (`more`). Après chaque partie : le rang donné par le jeu, la partie comptée par MineControl, le profil, les succès, le record d'une
course, et tout ce que porte le joueur (sac, effets, points de vie, attributs, étiquettes).

Dans tous les jeux, sans rien savoir de leurs règles (`scenarios.py`) :

| Nom | Situation |
|---|---|
| `quits` | `/hub` en pleine partie, l'un après l'autre |
| `cut` | la connexion coupée, puis le retour |
| `visitor` | quelqu'un arrive pendant la partie, puis regarde |
| `again` | tout le monde rejoue |
| `party` | un groupe suit son chef |
| `rebuilt` | la carte, bloc par bloc, avant et après |
| `naps` | l'arène s'endort, se vide et se réveille |
| `tricks` | tout ce qu'un client peut envoyer et que les fenêtres n'envoient jamais |

Le mobilier d'une arène peut arriver quelques secondes après les joueurs : les robots attendent le nombre exact d'objets, 12 secondes
au plus, et notent toute attente de plus de 5 secondes.

Ce qui échoue est rejoué une fois, seul sur le serveur. Le rapport le dit à part (« Played again alone »), et la campagne reste un
échec : réussir seul montre que la charge compte, pas que tout va bien.

Dans Hanako, `back` rejoue une capture suivie d'un départ et d'un retour.

Un robot peut avoir une connexion lente : `robot.lag = 0.1` retarde de 100 ms tout ce qu'il envoie.

## Ajouter un mini-jeu

1. Donner à son nom une fiche dans `SHEETS` : `games.py` pour les duels et les courses, `parlour.py` pour les jeux de société,
   `stories.py` pour les histoires. `win` joue la partie jusqu'au bout et rend ce que la fin doit être (`End`).
2. Ajouter `both` et `late` quand le jeu peut finir à égalité ou au bout du temps.
3. Les situations communes et les autres cartes du jeu sont couvertes d'elles-mêmes.

Un test du backend échoue tant qu'un jeu livré n'a pas sa fiche (`test_minigames_robots.py`).

## Les fichiers

- `protocol.py`, `player.py` : le protocole et un joueur. Les numéros des paquets sont lus dans le serveur, pas écrits ici.
- `lab.py` : le serveur d'essai, sa console, ses arènes.
- `pack.py`, `world.py` : ce que disent les fonctions livrées, et les blocs de la carte.
- `patience.py` : l'attente du mobilier et le second essai.
- `checks.py` : ce qui doit être vrai avant, pendant et après une partie.
