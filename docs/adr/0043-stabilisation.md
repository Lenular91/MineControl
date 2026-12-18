# 0043 – Préserver les mondes et maîtriser les accès

Décision du 17 décembre 2026 pour la branche de stabilisation.

## Sauvegarde et reprise

Une erreur d’énumération, un dossier vide, l’absence de `server.properties`
ou un changement de taille au cours de la lecture font échouer la sauvegarde.
La vérification ne garantit pas la cohérence des écritures simultanées d’un
plugin. Une sauvegarde de serveur arrêté reste préférable avant une migration.

L’extraction, l’adaptation des propriétés et le traitement du CLUF ont lieu
dans un répertoire temporaire voisin. Les renommages restent sur le même volume.

1. L’ancien dossier devient `.rollback-<id>` avant toute substitution.
2. Le dossier préparé prend sa place. Les éléments conservés, dont le jar
   du serveur et les journaux, y sont déplacés.
3. Une fois tous les déplacements réussis, l’ancien dossier passe dans
   `.trash-<uuid>`. Ce renommage valide le remplacement.

Au démarrage, tout dossier `.rollback-` identifié déclenche le retour
à l’état précédent avant le nettoyage. Une erreur de reprise bloque le
nettoyage. Ces tests simulent un arrêt de processus entre des renommages.
Ils ne modélisent pas une perte physique du disque.

Chaque tâche de sauvegarde a un identifiant. Une partie ou un export dont
la tâche a été remplacée échoue pour éviter de sélectionner un autre monde.

## Frontière du partage

Le transfert privé garde les anciennes sauvegardes et les données de plugins.
Les nouveaux fichiers de propriétés archivés excluent le secret de gestion.
Les anciennes archives restent intactes afin de conserver leurs empreintes.
Le manifeste peut inclure la configuration Fallen Kingdom. À l’import,
les références de sauvegarde sont vérifiées puis réaffectées aux nouveaux
identifiants. Le consentement à l’ouverture publique reste local au PC.

L’option `world_only=true` produit un ZIP distinct à partir d’une sauvegarde
vérifiée. Seuls `level.dat` et les fichiers de régions, entités et points
d’intérêt reconnus des dimensions standard y entrent. Ce contenu peut inclure
des données écrites par les joueurs. Le téléchargement contrôle le format demandé.

## Durée des accès

Les consoles distantes sont associées à la session qui les a ouvertes.
L’expiration, la déconnexion, le changement de mot de passe et la désactivation
déclenchent la fermeture, y compris si aucun message ne transite.

La migration `0021` donne à `allow_public` la valeur fausse pour chaque serveur
existant. Sans accord, l’ouverture du port du jeu exige une liste blanche
active dans le fichier de configuration. Son contrôle périodique demande la
fermeture en cas de changement. Une fermeture non confirmée reste visible et
est retentée. Il existe un délai de détection et la box peut rester indisponible.

Chaque profil nettoie au démarrage les redirections des serveurs connus de
sa propre base. Un profil vide ne contacte pas la box pour ce nettoyage.
`scripts\preview.cmd` lance un profil distinct sur le port 8791. Les anciennes
versions de MineControl ne peuvent pas ouvrir la base migrée.

## Suivi de la revue

Les scripts `start.cmd` et `scripts\app.cmd` utilisent aussi ce profil par
défaut. Les scripts de test refusent le dossier standard installé après
résolution du chemin. Seul `scripts\preview.cmd` force le chemin d’essai
quand une variable d’environnement désigne un autre dossier personnalisé.
La fenêtre de test utilise ses propres objets Windows et ne propose pas
le démarrage automatique. La version installée garde ses réglages.

Le tableau de bord signale le profil de test et compte les dossiers
`.recovery-…` à chaque mise à jour de l’état du backend. Le contrôle
ne parcourt pas le contenu des mondes et ne supprime aucun fichier.
