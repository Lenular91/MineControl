# 0048 - Soirée Fallen Kingdom

Décision du 20 décembre 2026. Complète [0047](0047-fallen-kingdom.md).

## Choix du terrain

Une carte publiée a un nombre fini de bases. Le formulaire filtre les
fiches des auteurs selon la capacité et propose d’abord le format exact.
Le backend contrôle l’identifiant et la capacité, vérifie les pseudos,
écarte les doublons et réserve une place au maître du jeu. Les équipes
peuvent rester incomplètes pendant la préparation.

MineControl ne télécharge ni ne distribue ces cartes. Seul l’import local
de monde est utilisé. La sélection diffère la préparation jusqu’à confirmation
du terrain actif ou retour explicite au calcul automatique. La migration
`0023` ajoute un dictionnaire de terrains à `fk_games`. Chaque monde a
son centre, son côté et sa capacité. La clé vide, impossible comme nom
de monde, garde la suggestion encore à confirmer. Le transfert privé
préserve les terrains et les équipes actives. Les archives antérieures
restent importables. Les plans alternatifs restent locaux.

Sur un terrain aménagé, le serveur doit être arrêté pour changer les limites.
La préparation permet au maître du jeu de rejoindre la liste blanche.
La pose et le lancement demandent ensuite des centres choisis. Le contrôle
porte sur l’emprise carrée des bases. Aucune commande ne demande de mur.
Le maître du jeu valide chaque lien de pose la main vide dans Minecraft.

## Événements et état du plugin

Le plugin conserve son état et ses fichiers. Le modèle d’ATH produit des
liens de commandes fixes à cliquer dans l’éditeur du plugin. Les messages
diffusés à tous utilisent un composant texte JSON et un préfixe coloré.
L’API refuse les contrôles, commandes libres, objets hors liste et propriétés
supplémentaires. Le rappel automatique concerne le calendrier demandé.
Il n’atteste pas que le plugin a accepté chaque règle. Il compare le dernier
jour observé au suivant, sans extrapoler le temps de jeu. Aucun ancien
jour n’est rejoué quand l’option est activée en cours de partie.

Mise à jour (22 décembre 2026) : le modèle d’ATH et les lignes sont envoyés
par la console, sans lien. Le plugin numérote les lignes depuis le bas.
MineControl remet donc le tableau à zéro, attend la réponse du plugin, pose
ses lignes puis retire celles qui dépassent. La commande `undo` du plugin
n’est plus proposée : elle devient fausse au-delà de dix modifications.

Mise à jour (phase 42) : le coffre de ravitaillement programmé, son
marqueur et son minuteur sont retirés. Les coffres à crocheter de
FallenKingdom les remplacent ([ADR 0050](0050-organisation-fk.md)). Les
paragraphes suivants décrivent l’ancien fonctionnement.

Le minuteur du coffre vit dans le processus MineControl et dépend de
l’identité de la session Java. Fermer l’onglet laisse le suivi actif.
L’arrêt de la session termine l’événement. Les pauses et états incertains
suspendent le décompte. Le service utilise une horloge monotone et un
verrou commun aux contrôles de partie et aux événements.

Le plan cherche à réduire l’écart entre les distances horizontales aux
centres des bases par une grille affinée. Il exclut les bases et leur marge
de cinq blocs, ainsi que les abords de la bordure. Le relief reste inconnu.

Un `item_display` temporaire porte un identifiant aléatoire unique.
La réponse de la console à la lecture de ses marques lance le verrou.
Un second contrôle vérifie que le marqueur est encore chargé à l’échéance.
Une seule commande conditionnelle tente de poser un coffre avec son butin
dans l’air, sans remplacer de bloc ni former un double coffre. Un message
en jeu dépend du résultat de la pose. L’interface indique l’envoi.
L’annulation cible uniquement ce marqueur. Une zone déchargée ou une
interruption brutale peut laisser une décoration sans butin. Aucun chargement
permanent de chunk et aucune modification du plugin ne sont nécessaires.

## Vérification en jeu à effectuer

- Importer une copie de la carte Oldschool sur Paper 26.3, confirmer la
  bordure et placer les deux bases. Vérifier le refus d’une troisième équipe.
- Contrôler les valeurs du tableau côté joueur, les messages d’équipe et
  le passage de jour. Comparer les annonces avec les règles du plugin.
- Essayer une apparition immédiate près du maître du jeu, une pause, une
  reprise et un verrou de dix secondes. Vérifier le contenu et l’absence
  de doublon. Refaire le test en bloquant la case puis en quittant la zone.
- Sur 1.8.8, vérifier les liens de gestion et l’absence de pose de coffre.
