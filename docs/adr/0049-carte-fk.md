# 0049 - Carte de terrain et parcours des bases

Décision du 20 décembre 2026. Complète [0048](0048-soiree-fk.md).

## Lecture du monde actif

Le maître du jeu doit pouvoir préparer une carte construite sans chercher
chaque centre en vol. L’API `GET /servers/{id}/fk/terrain` sélectionne le
monde Java actif selon les mêmes contrôles de chemin que la bibliothèque.
Elle lit la surface des régions Anvil du monde principal local, dans le
répertoire historique ou celui des dimensions récentes. Les sections
numériques et à palette peuvent coexister. Chaque pixel représente un bloc.
L’ombrage vient des différences de hauteur. Les couleurs sont indicatives.

La lecture fonctionne sur une carte importée avant le premier démarrage.
Le décodeur borne les tailles, les listes et la profondeur NBT. Il accepte
les chunks bruts, gzip et zlib. Les chunks externes, LZ4, illisibles ou
incohérents sont ignorés et signalés. L’analyse se limite à une fenêtre de
2 048 blocs de côté, 4 096 entrées, 512 Mio de secteurs et un budget de
40 secondes contrôlé entre les chunks. Un seul rendu à la fois, sans
transaction ouverte pendant la lecture. Le navigateur partage l’instantané
entre les bases et les événements. Une relecture se demande explicitement.
Aucune image de monde tiers dans le dépôt ou le transfert.

## Attribution

Le détecteur compare les quatre bords de carrés contrastés aux coins de
niveau proche. Il cherche entre deux et dix plateformes séparées de même
rayon, de 4 à 200 blocs. Il tolère un mât ou des décorations au centre.
Avec des sites en surnombre, il maximise la plus petite distance entre
les sites retenus. Les couleurs de laine ou de béton identifiables au
centre orientent ensuite le choix des équipes.

Cette géométrie peut confondre des toitures avec des bases ou ignorer
une construction irrégulière. Le maître du jeu voit et confirme la
proposition en une action. Le serveur garde quatre analyses au maximum
en mémoire. `POST /fk/terrain/apply` prend un jeton opaque. Il revalide
l’identité du répertoire, le monde, les équipes et leurs couleurs, la
capacité, la bordure et les chevauchements. Les données proviennent du
plan en mémoire. La validation remplace les centres et les rayons pour ce
format dans les champs existants de MineControl. Une bordure existante
reste inchangée. Une nouvelle bordure calculée sur l’étendue sauvegardée
nécessite l’arrêt du serveur. Aucun mur n’est demandé.

## Pose en jeu

La commande de pose exige un joueur. Le parcours réutilise la
téléportation et le lien privé déjà utilisés par **Aller à la base**.
Il avance seulement après une nouvelle ligne complète de journal de
commande correspondant au maître du jeu, à l’équipe et au rayon attendus.
Un message de chat ne valide aucune étape. Le journal indique l’émission
de la commande. Seul le plugin en connaît le résultat.

Le parcours appartient à la session Java. Il s’interrompt après deux
minutes sans commande reconnue, lors d’un changement de plan ou au début
du jeu. Le maître du jeu peut l’annuler et reprendre individuellement.
Le lancement et la préparation sont bloqués pendant le parcours.
Aucun changement du plugin, de ses fichiers ou du schéma de base.

## Essai à faire sous Windows

Importer le ZIP dans le profil d’aperçu, comparer chaque contour au
terrain puis appliquer. Vérifier la réouverture du plan. Démarrer Paper,
préparer, connecter le maître du jeu et tester le parcours main vide.
Contrôler la position après chaque téléportation et la réponse du plugin.
Essayer également l’annulation, des commandes non journalisées et la
reprise individuelle. Vérifier que le coffre vise le bloc choisi après
zoom et déplacement.
