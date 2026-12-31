# 0103 - Des mises à jour qui survivent à une coupure

- **Complète** : [ADR 0054](0054-panneau-soiree.md), [ADR 0065](0065-linux.md), [ADR 0099](0099-cartes-endormies.md)

## Contexte

- « Mettre à jour » remplace environ 10 600 fichiers d'un serveur de mini-jeux arrêté : le datapack et les réglages des plugins.
- En cas d'erreur, l'application remettait déjà les anciens fichiers. Mais si l'ordinateur s'éteignait pendant le remplacement, personne ne finissait le travail :
  le serveur pouvait garder un mélange de deux versions, sans que rien ne le dise.
- Après une mise à jour réussie, il n'y avait ni trace, ni retour possible.
- Sous Linux, l'installateur de MineControl supprimait l'ancien programme une fois le nouveau en marche. Si le nouveau ne répondait pas, il s'arrêtait là, et
  une coupure entre deux déplacements laissait la machine sans programme.

## Décision

- **Tout ou rien, même après une coupure** (`file_swap.py`). Les nouveaux fichiers sont préparés à côté, dans `.minecontrol-update`. Un journal est écrit sur le
  disque avant chaque étape. Il dit toujours quoi faire ensuite :

| Coupure pendant | Ce que fait MineControl au redémarrage |
|---|---|
| La préparation | Le serveur n'avait pas été touché : il jette la préparation |
| Le remplacement | Il remet chaque ancien fichier à sa place |
| La fin | Il relit tous les fichiers. S'ils sont justes, il termine. Sinon, il remet les anciens |

- **Les fichiers sont vérifiés deux fois.** Avant le remplacement, chacun est relu et comparé à ce qui devait être écrit, puis confié pour de bon au disque. Après,
  tous sont relus à leur place. Les anciens sont déplacés, jamais recopiés.
- **La récupération est automatique**, au lancement de MineControl et avant chaque démarrage du serveur. Elle peut elle-même être coupée, puis reprise. Un serveur dont
  la mise à jour n'a pas pu être terminée refuse de démarrer, avec la raison.
- **Un journal des mises à jour** est gardé dans la base : dates, versions, nombre de fichiers, résultat, et s'il a fallu récupérer après une coupure.
- **Retour à la version précédente.** Les fichiers remplacés par la dernière mise à jour restent dans `minigames-previous`. On peut y revenir, puis repartir en avant. Les
  réglages changés entre-temps dans `server.properties` sont gardés.
- **Une sauvegarde du serveur** peut être faite juste avant, au choix.
- **Une vérification à la demande** compare le datapack installé à celui de cette version de MineControl.
- **Installateur Linux.** Le programme et la base sont gardés jusqu'à ce que le nouveau réponde. S'il ne répond pas en une minute et demie, l'ancien programme, sa
  base et son service reviennent. La base refusée est mise de côté, jamais effacée. Si le courant part entre deux déplacements, le service remet lui-même l'ancien
  programme au démarrage de la machine.
  Le retour se fait aussi quand systemd refuse de démarrer la nouvelle version, quand une étape du remplacement échoue, et quand l'installation est interrompue (Ctrl+C, connexion SSH perdue). La base est d'abord copiée, puis mise en place : si le disque est plein, rien n'est perdu et l'ancien programme n'écrit pas dans la base du nouveau.
  La base n'est jamais touchée tant que le service tourne. L'installateur demande à systemd l'état du service **et** s'il reste un processus : « en train de s'arrêter »,
  ou pas de réponse, compte comme « en marche ». Avant la mise à jour, il s'arrête là sans rien changer. Pendant un retour en arrière, il essaie trois fois, puis laisse tout
  en place et dit où sont l'ancien programme et sa base.

## Ce qu'une mise à jour ne touche jamais

- Les mondes en dehors du datapack, les données des joueurs, la liste blanche, les opérateurs.
- Les manches, donc les classements et les records, les profils, les titres et les succès. Le retour en arrière n'y touche pas non plus : ce qui a été joué depuis
  reste acquis.

## Mesures

Serveur d'essai sous Windows, vraie application, vrai paquet de 10 592 fichiers.

- La mise à jour complète prend 21 secondes, serveur arrêté. Mesurées à part, l'écriture des fichiers prend environ 3 secondes, et leur relecture en les confiant
  au disque, environ 7. Une par une, ces deux étapes auraient pris une minute : seize fichiers sont traités à la fois.
- L'application a été tuée à six moments d'une vraie mise à jour, dont trois pendant le remplacement et un après. Chaque fois, le redémarrage suivant a rendu une
  version entière en 4 à 6 secondes : aucun fichier abîmé, manquant ou en trop. Le monde et les 198 manches n'ont pas bougé.
- Les tests coupent aussi le travail avant chaque écriture et chaque déplacement, coupent la récupération elle-même, tuent un vrai programme, et remplissent des
  fichiers de zéros comme le fait parfois un disque après une coupure.

## Conséquences

- Le premier démarrage de MineControl après une coupure peut prendre quelques secondes de plus.
- Un seul retour en arrière est possible, vers la dernière version remplacée. Ses fichiers prennent environ 70 Mo et ne sont pas dans les sauvegardes.
- La vérification à la demande ne connaît que la version fournie avec MineControl. Un serveur resté à une autre version ne peut pas être comparé.
- L'application pour Windows garde son installateur habituel. Le retour automatique du programme lui-même ne concerne que Linux.
- L'installateur Linux est testé avec un faux systemd. Un vrai essai sur la machine reste à faire à la prochaine installation.
