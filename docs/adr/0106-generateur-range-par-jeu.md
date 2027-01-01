# 0106 - Le générateur de Hanami, rangé par jeu

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0070](0070-cartes-en-structures.md), [ADR 0100](0100-travail-des-arenes.md),
  [ADR 0101](0101-des-arenes-par-centaines.md)

## Contexte

- `tools/minigames` comptait 125 fichiers dans un seul dossier. `build.py` en faisait 3 765 lignes, et l'importer lançait une construction : aucun test ne pouvait
  lire le générateur.
- Ajouter un jeu touchait 15 à 19 fichiers communs, dont plusieurs listes de noms à tenir d'accord.
- Des jeux importaient les outils d'un autre jeu. Changer l'un demandait de relire l'autre.
- Chaque essai redessinait les 59 cartes, même pour un mot changé dans une fenêtre. Le programme principal gardait tous leurs blocs en mémoire (5 Gio en tout).

## Décision

- **Un dossier par jeu** (`jeux/<id>/`), avec sa fiche, ses règles, sa carte, ses fenêtres et ses images. Un jeu n'en importe jamais un autre : un test le vérifie.
- **Quatre dossiers communs** : `moteur/` (ce qui arrive à n'importe quel jeu), `lobby/`, `rendu/` (barres, icônes, fenêtres), `outils/` (ce que plusieurs jeux partagent, dessin
  et règles séparés).
- **Une fiche par jeu** (`fiche.py`) : de simples données, sans classe. Ses mots sont expliqués dans `jeux/cles.py`. Un mot inconnu ou manquant arrête la construction.
- **Un ordre écrit à la main** (`GAMES_IN_ORDER` dans `jeux/liste.py`), jamais lu sur le disque : les mondes gardent les numéros des arènes.
- **Le moteur demande à chaque jeu ce qu'il offre** (règles, barre, profil, décor). La liste est en tête de `moteur/regles.py`. Il ne nomme plus aucun jeu pour cela.
- **`build.py` ne fait que l'ordre des étapes.** L'importer n'écrit rien et ne lance rien : un test le vérifie.
- **Les blocs restent dans le programme qui a dessiné la carte.** Il ne rend que ce que la suite demande : comptes, places, structures, et les blocs qu'un combat redessine.
- **Un cache des cartes, seulement si on le demande** (`--cache`).
  - Une carte est reprise si rien de ce qui la fait n'a changé : les mots de sa fiche que les dessins lisent, le texte de tous les modules que son dessin peut atteindre, les
    données à côté, les versions de Python et de zlib.
  - Les règles, les textes et les fenêtres n'en font pas partie. Un dessin qui lirait un autre mot de la fiche arrête la construction au lieu de fausser le cache.
  - Un fichier abîmé, coupé, inconnu, ou dessiné pendant qu'une source changeait, n'est jamais utilisé. Il ne peut contenir que des nombres et des textes. Quelle que soit l'erreur à sa lecture, la carte est redessinée.
  - Chaque fichier est écrit à côté, puis mis en place d'un coup : une construction coupée, ou deux à la fois, ne laissent que des fichiers entiers.
- **Le générateur ne lit que ses sources, jamais les copies compilées de Python** (`.pyc`), dans le programme principal comme dans ceux qui dessinent. Python juge une
  copie à la taille et à la date, en secondes, de sa source : un bloc remplacé par un autre de même longueur juste après une construction redonnait l'ancienne carte, avec ou
  sans cache.
- **L'archive livrée vient toujours d'une construction complète, sans cache.**

## Ce qui n'a pas changé

Rien pour les joueurs. L'archive et le pack de textures sont identiques, octet pour octet, à ceux d'avant. Les identifiants, les coordonnées, les scores, les succès et les
records sont les mêmes, et `REVISION` comme `MAP` n'ont pas bougé.

## Mesures

Sur le même PC. Une construction sans cache varie de 120 à 180 secondes selon ce que fait la machine.

| | Avant | Maintenant |
|---|---|---|
| `build.py` | 3 765 lignes | 102 |
| Construction complète, mesurée deux fois en alternance | 151 et 175 s | 138 et 142 s |
| Mémoire, tous les processus | 5,0 Gio | 3,5 Gio |
| Mémoire, programme principal | 3,1 Gio | 0,8 Gio |
| Avec le cache, rien de changé ou seulement des règles | | 61 s, 0,3 Gio |
| Avec le cache, une carte changée | | 64 s |
| Avec le cache, six grandes cartes d'un jeu | | 131 s |
| Avec le cache, un outil de toutes les cartes | | comme sans cache |
| Fichiers communs touchés par un nouveau jeu | 15 à 19 | 2 ou 3 |

Un jeu d'essai ajouté dans une copie a touché `jeux/liste.py`, `build.py` et `lobby/hub.py`. La boussole n'a plus de case que pour la famille « Création » (trois jeux), et
la place du hub n'y a plus d'emplacement libre. Cette limite existait déjà : les menus à pages la lèveront.

## Écarté

- **Découvrir les jeux en lisant les dossiers** : un dossier renommé aurait décalé tous les numéros.
- **Des classes pour les jeux, un système d'extensions** : une fiche et des fonctions suffisent.
- **Découper les longues fonctions `rules()`** : elles se lisent de haut en bas, et le risque ne rapporte rien.
- **Mettre le cache en marche par défaut** : une livraison ne doit dépendre de rien d'autre que des sources.

## Où sont passés les fichiers

Les ADR plus anciens nomment les fichiers d'alors. `git log --follow <fichier>` donne le reste.

| Avant | Maintenant |
|---|---|
| `build.py` | `build.py`, `moteur/boucle.py`, `pose.py`, `regles.py`, `greffons.py`, `services.py`, `soiree.py`, `sortie.py`, `archive.py`, `outils/regles/course.py`, `rendu/barres.py`, `menus.py`, `lobby/accueil.py`, `panneaux.py` |
| `arenas.py` | `jeux/<id>/fiche.py`, `jeux/liste.py`, `moteur/arenes.py` |
| `hide.py`, `loup.py`, `murder.py`, `hanako.py`, `kamikakushi.py`, `batir.py`, `plongeon.py`, `bal.py`, `bateaux.py`, `voltige.py`, `armes.py`, `etendard.py` et les autres règles | `jeux/<id>/regles.py` |
| `jump.py` | `jeux/jump/spirale.py` |
| `village.py`, `ryokan.py`, `hameau.py`, `puits.py`, `navire.py` et les autres cartes | même nom, dans le dossier du jeu |
| `peintres.py` | `jeux/pictionary/theatre.py`, `jeux/telephone/maison.py`, `outils/dessin/theatres.py` |
| `duels.py`, `boutique.py`, `metal.py`, `toile.py`, `sculpture.py`, `monstres.py` | `outils/regles/` |
| `decor.py`, `pistes.py`, `plane.py`, `relief.py`, `sculpte.py`, `pagoda.py` | `outils/dessin/` |
| `veille.py`, `structures.py`, `partage.py`, `numeros.py`, `salles.py`, `places.py` | `moteur/` |
| `hub.py`, `profil.py`, `groupes.py`, `titres.py`, `fondateur.py`, `classement.py` | `lobby/` |
| `hud.py`, `fenetres.py`, `vignettes.py`, `glace.py` | `rendu/` |
