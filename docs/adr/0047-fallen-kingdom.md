# 0047 - Préparation et suivi de Fallen Kingdom

Décision du 20 décembre 2026 pour la phase 39. Elle complète les décisions
sur [Fallen Kingdom](0042-fallen-kingdom.md) et les [mondes](0046-mondes.md).

## État observé

Le suivi sépare l’ordre envoyé, la phase observée et le dernier jour connu.
Une minute après un lancement sans réponse, une partie peut encore être
en attente. Aucun minuteur ne confirme un lancement. Un nouvel ordre de
pause ou de reprise est possible après dix secondes sans réponse si la
dernière phase confirmée le permet. L’arrêt reste possible pendant un
lancement en attente de confirmation.

Le serveur doit être prêt. La console et `save.yml` fournissent les seules
observations de partie. L’horodatage du jour est indépendant d’une réponse
de pause ou de reprise. Si une version du plugin écrit un message explicite
comme `[Fk] Jour 3` en console, il peut avancer l’affichage. La version
essayée en phase 34 diffuse les changements de jour aux joueurs seulement.
Il faut alors attendre la sauvegarde, normalement toutes les cinq minutes.
Un serveur hors ligne présente son historique séparément.

Avant d’envoyer `fk game start`, le service recontrôle la session du serveur,
les équipes et le plan après la sauvegarde. Un arrêt suivi d’un redémarrage
pendant la sauvegarde annule la demande de lancement.

## Cartes et équipes

Le sélecteur réutilise la bibliothèque de mondes, le contrôle du ZIP et la
confirmation du changement à l’arrêt. Une tâche de pré-génération FK encore
vierge peut suivre la première carte choisie. Une partie sauvegardée en
cours ou en pause empêche le changement de monde.

La migration `0022` ajoute `map_plans` et `layout_world` à `fk_games`.
Les équipes des serveurs existants restent en place. Chaque plan est
associé au serveur, au dossier du monde et au nombre d’équipes. Il contient
l’effectif prévu, les positions par ordre d’équipe, les rayons, les blocs
et l’indication de placement manuel. Un changement de carte conserve la
composition des équipes. Après une restauration, le nom du monde est relu
avant de présenter ou d’utiliser les emplacements. Les plans locaux des
autres cartes ne font pas partie du transfert privé.

Les recommandations privilégient les plans dont l’effectif est le plus
proche. Le plan du groupe utilise un point indiqué par le maître du jeu,
la place disponible et la taille des bases. Aucune position de joueur
n’est collectée. Avant de valider, le service vérifie la bordure et
l’absence de contact entre les bases carrées. La pose en jeu nécessite
toujours une vérification du relief et un clic du maître du jeu.

## Commandes et messages

Les actions en jeu sont choisies dans une liste fermée. Le serveur
vérifie la présence du maître du jeu, le nom de l’équipe, les blocs,
le texte, les lignes et les couleurs selon l’action. Le lien privé utilise
le même mécanisme que la pose des bases. Il contient une commande `/fk`.
MineControl signale uniquement l’envoi du lien. L’annonce à copier est
produite dans le navigateur à partir des réglages enregistrés et des
équipes, sans adresse réseau ni coordonnées.

Le plugin reste téléchargé depuis Modrinth. Aucun fichier interne de
FallenKingdom n’est modifié, y compris les annonces de `display.yml`.
Le suivi lit uniquement la sauvegarde du plugin.

## Vérification en jeu à effectuer

Sur deux serveurs d’aperçu jetables, un récent et un en 1.8.8, vérifier
les cas suivants avec le maître du jeu connecté.

- Alterner deux mondes et deux répartitions, puis vérifier les bases en jeu.
- Tester les liens des salles, du kit et du tableau avec la version installée.
- Lancer, attendre une confirmation, mettre en pause puis reprendre. Comparer
  le jour sauvegardé au jour en jeu.
- Arrêter la partie puis le serveur. Rejouer et vérifier le monde restauré
  avant de redémarrer. Les essais automatisés simulent les réponses du plugin.
