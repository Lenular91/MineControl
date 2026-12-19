# 0046 - Mondes d’un serveur

Décision du 19 décembre 2026 pour la phase 38.

## Contexte

Le transfert privé recrée un serveur complet et la restauration remplace
ses fichiers. Pour essayer une carte ou garder deux variantes d’un même
monde, il faut pouvoir les conserver côte à côte.

## Décision

L’onglet Mondes lit les dossiers de premier niveau contenant `level.dat`.
La propriété `level-name` choisit le monde du prochain démarrage, avec
`world` par défaut. Les dossiers Paper `_nether` et `_the_end` restent
attachés au monde principal. La liste est calculée à la demande sans
ajouter de table ni de migration.

La duplication recopie le dossier local, y compris les données de joueurs,
les datapacks et les dimensions personnalisées. Elle omet `session.lock`
et le `uid.dat` à la racine de chaque monde. Les liens et jonctions
interrompent la copie. Le ZIP reçu par l’API transporte uniquement les
fichiers retenus par le filtre de l’export « carte seule » vers le nouveau
dossier. Le reste est ignoré. Le serveur borne l’envoi à 4 Gio, le répertoire
central à 16 Mio, le nombre d’entrées à 100 000 et les fichiers extraits à
16 Gio. Il contrôle les chemins, les collisions, les types, le volume, la
lecture des entrées sélectionnées et l’espace disponible. Le contrôle de
`level.dat` vérifie le flux gzip, une limite de 32 Mio et le début du
composé NBT contenant `Data`. Il ne valide pas toute la structure du
monde ni sa compatibilité avec une version du jeu.

Une réservation par serveur exclut les écritures concurrentes protégées
par le gestionnaire de sauvegardes. Le transfert réseau écrit dans le
cache et libère la réservation pendant l’envoi. Le serveur doit encore
être installé et arrêté à la fin de l’envoi. La destination est vérifiée
de nouveau avant publication, y compris le nom configuré avant le premier
démarrage. Les copies et extractions passent par un dossier temporaire
sur le même volume que le serveur.

La sélection exige un dossier existant et le nom précédemment affiché.
Elle écrit `level-name` de manière atomique en conservant les autres
propriétés. Le réglage manuel permet toujours de demander un nouveau
monde. Les deux parcours bloquent les changements pendant une
pré-génération et effacent le suivi terminé lors d’un changement. Ils
ne lancent ni le serveur ni une nouvelle tâche.

## Conséquences

Aucune création ne sélectionne automatiquement le dossier. Les mondes
du serveur partagent les mêmes plugins, paramètres et données de gestion.
Ils sont inclus dans les sauvegardes complètes. Une copie locale n’offre
donc pas une sauvegarde indépendante.

La publication renomme les dimensions Paper séparées avant le monde
principal. Si le renommage échoue, le service tente de remettre les
dimensions dans le dossier temporaire. Une coupure brutale entre les
renommages peut laisser une dimension isolée sous le nouveau nom. La
création suivante refusera ce nom déjà pris. Le dossier original et le
choix du monde restent en place.
