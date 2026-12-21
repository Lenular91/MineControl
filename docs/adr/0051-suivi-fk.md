# 0051 - Panneau du maître du jeu et positions sur la carte

## Décision

Le panneau **En jeu** utilise les commandes du serveur et les équipes
enregistrées dans MineControl. Il ne demande aucun module supplémentaire.
Les commandes ne modifient ni les fichiers du plugin ni sa configuration.

La route POST `/fk/roster` lit les joueurs en ligne. Seule l’option explicite
`locate=true` demande leurs champs `Dimension` et `Pos` via deux commandes
`execute as @a run data get entity @s` sur Java 1.16 et plus récent.
La console et les journaux Minecraft contiennent alors les coordonnées.
La liste reste disponible sans cette option. Une liste inconnue est distincte
d’une liste vide.

Les réponses doivent provenir de la console, nommer un joueur observé en
ligne et comporter une dimension et trois coordonnées finies dans les limites
du monde. Le serveur dispose de 1,5 seconde pour répondre. Un seul relevé est
demandé par serveur sur deux secondes, même avec plusieurs clients. Le panneau
interroge le serveur toutes les trois secondes. Chaque relevé repart de zéro.
Les positions du Nether et de l’End ne sont jamais projetées sur la surface.

Le bouton **Rejoindre** envoie uniquement un pseudo cible à `/fk/join`.
Le backend choisit le maître enregistré et vérifie les deux pseudos et leur
présence en ligne. Une demande de téléportation ne prouve pas l’arrivée.

## Coffres

La vérification initiale protège les modifications déjà visibles dans le jeu.
Les commandes de remplacement restent successives. Après l’envoi, le service
relit les 27 cases et compare les données obtenues au contenu demandé.
Il refuse la réutilisation d’une édition après changement d’exécution.
Un échec partiel ne déclenche aucune réécriture automatique. L’organisateur
doit relire le coffre pour voir quelles cases ont changé. Une intervention
simultanée pendant la série de commandes reste possible.

## Vérification en jeu

- Dans un profil de test, essayer deux comptes sur Paper. Vérifier les positions
  annoncées et les coordonnées négatives, puis traverser un portail.
- Rejoindre un joueur et vérifier le déplacement du seul maître. Déconnecter
  la cible et recommencer. Vérifier la fin des requêtes en quittant le panneau.
- Modifier un coffre, contrôler le résultat dans Minecraft, puis essayer
  une édition concurrente et une zone déchargée. Vérifier la conservation
  des objets personnalisés et le refus d’une édition après redémarrage.
