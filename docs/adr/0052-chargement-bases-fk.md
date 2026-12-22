# 0052 - Chargement des bases avant une partie Fallen Kingdom

## Contexte

Au départ, le plugin téléporte tous les joueurs vers leurs bases en même
temps. Le serveur doit alors charger toutes les bases d’un coup. Sur le
serveur d’un tiers, tous les joueurs ont été déconnectés à ce moment. La cause
probable est un serveur figé, sans journal pour la confirmer.

## Décision

Entre la sauvegarde « Avant la partie » et `fk game start`, MineControl charge
les alentours de chaque base avec `forceload add`, disponible depuis
Minecraft 1.13.1. La commande répond une fois ses chunks chargés : MineControl
attend cette réponse avant d’envoyer la suivante.

- Rayon : la distance d’affichage du serveur, entre 2 et 10 chunks, réduit
  pour rester sous 4 000 chunks au total. Le reste arrive progressivement.
- Taille : 64 chunks déjà enregistrés par commande, 4 s’ils sont à générer.
  Une pause au moins égale au temps de réponse sépare deux commandes.
- Les chunks à générer sont comptés dans les en-têtes des fichiers de région.
  « Générer maintenant » fait le même parcours sans lancer la partie.
- « Lancer sans attendre » interrompt le chargement et lance la partie.

## Libération

Le monde retient les chunks forcés. MineControl note donc ses zones en base
de données (migration `0025`) avant la première commande. Il les libère une
minute après le départ, après un échec ou à sa fermeture. Si le serveur
s’est arrêté entre-temps, elles sont libérées à son prochain démarrage.
`forceload query` est lu d’abord : les chunks forcés par quelqu’un d’autre
ne sont ni ajoutés ni libérés. `forceload remove all` n’est jamais utilisé.

## Échecs

Sans réponse à la première question, la partie est lancée comme avant. Si le
serveur cesse de répondre pendant le chargement, elle n’est pas lancée et
l’erreur est affichée. Les versions sans `forceload` gardent le lancement direct.

## Limites

Les commandes apparaissent dans la console, et dans le chat des opérateurs
selon les réglages du serveur. Un chunk en cours de création compte comme
généré. Les PC des joueurs reçoivent et affichent toujours toute la carte.
