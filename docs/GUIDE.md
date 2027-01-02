# Guide d'utilisation

Ce guide décrit MineControl fonction par fonction. Pour une présentation,
voir le [README](../README.md).

## Installer MineControl

Téléchargez `MineControl-Setup-<version>.exe` depuis les [releases](https://github.com/Lenular91/MineControl/releases/latest) et lancez-le. L'installateur
n'est pas signé : si Windows affiche « Windows a protégé votre ordinateur »,
cliquez sur « Informations complémentaires », puis « Exécuter quand même ».

MineControl s'ouvre dans sa propre fenêtre. La fermer la cache seulement :
MineControl continue en arrière-plan, avec une icône près de l'horloge :
« Ouvrir MineControl », « Ouvrir dans le navigateur », « Démarrer avec
Windows » (désactivé par défaut) et « Quitter », qui arrête d'abord
proprement vos serveurs. Vos serveurs, mondes
et sauvegardes restent dans `%LOCALAPPDATA%\MineControl` : une mise à jour ne
les touche pas, et la désinstallation les garde sauf si vous demandez de les
effacer.

Pour un mini PC ou un serveur sous Linux, suivez [ce guide](LINUX.md).

## Personnaliser MineControl

Ouvrez **Paramètres** dans le menu principal. Les modifications s’appliquent
immédiatement. **Réinitialiser** demande confirmation avant de restaurer les
quatre onglets. Les réglages de chaque serveur restent dans son onglet
**Réglages**.

- **Apparence** propose quatre thèmes. MineControl s’ouvre sur Hanami, un
  jardin japonais la nuit. Crépuscule, Boréal et Obsidienne restent à un clic ;
  Obsidienne a un fond noir. La baguette associe la couleur d’accent au thème.
  Si vous choisissez une des huit couleurs, elle reste la même quand vous
  changez de thème.
  Vous pouvez aussi ajuster la taille, les espacements et les coins des cartes,
  utiliser la pleine largeur ou réduire le menu à ses icônes sur ordinateur.
  MineControl respecte la réduction des animations demandée par le système.
- **Tableau de bord** permet de retirer la bannière illustrée de l’accueil
  et les couvertures des serveurs. Vous pouvez aussi mettre les mesures de la
  machine en premier et choisir les blocs visibles. Les serveurs et les
  alertes de récupération restent affichés. **Personnaliser** ouvre cet
  onglet directement depuis le tableau de bord.
- **Console** affiche des exemples pour choisir la taille du texte,
  l’interligne et le retour à la ligne. Le réglage vaut pour tous les serveurs.
- **Confidentialité** permet de masquer l’adresse publique dans la carte
  **Jouer avec des amis** et le chemin du disque sur le tableau de bord.
  **Copier** place l’adresse réelle dans le presse-papiers. Vérifiez le
  contenu de la console et des journaux avant de partager votre écran.

La fenêtre Windows, les navigateurs et le téléphone conservent chacun leurs
préférences. Les onglets d’un même navigateur ouverts à la même adresse
se synchronisent. Si le stockage local est bloqué, un message signale que
les choix disparaîtront au rechargement. L’aperçu utilise une adresse
distincte de la version installée.

![Paramètres : les quatre thèmes et les couleurs d’accent](images/themes.png)

Avec Hanami, chaque serveur a sa lanterne en haut du tableau de bord : allumée
quand il tourne, à demi allumée quand il démarre ou s’arrête, éteinte quand il
est arrêté. La bannière en montre huit au plus, sur un écran assez large.

## Créer un serveur

« Serveurs » puis « Nouveau serveur ». L'onglet « Survie » crée un serveur
classique ou un Fallen Kingdom ; l'onglet « Mini-jeux » est décrit
[plus bas](#créer-un-serveur-de-mini-jeux). Pour un serveur classique :

1. **Version** : le logiciel (Vanilla, Paper, Fabric, NeoForge ou Forge) et
   la version de Minecraft. Les versions sont classées en versions stables,
   snapshots et anciennes versions ; MineControl indique si le logiciel
   existe pour cette version et quel Java il faut (installé en un clic).
2. **Réglages** : nom, mémoire, port, nombre de joueurs, mode de jeu,
   difficulté, message d'accueil et icône.
3. **Confirmation** : serveur optimisé, pré-génération du monde et
   acceptation du [CLUF de Minecraft](https://aka.ms/MinecraftEULA). Sans
   elle, le serveur est installé mais ne démarre pas : vous pourrez
   l'accepter plus tard.
4. **Installation** : téléchargement depuis la source officielle et
   vérification de l'empreinte.

« Depuis un modpack » crée un serveur à partir d'un pack Modrinth (catalogue
ou fichier `.mrpack`).

## Organiser sa bibliothèque

Dans **Serveurs**, choisissez les cartes illustrées ou la liste compacte.
Avec un seul serveur, la carte occupe la largeur disponible. Cliquez sur
son nom pour ouvrir sa fiche. Le menu **…** propose **Exporter** et, une
fois le serveur arrêté, **Supprimer**. La suppression demande toujours de
retaper le nom du serveur.

![Bibliothèque de MineControl avec trois serveurs d’exemple](images/server-library.png)

- **L’étoile** place le serveur en tête, quel que soit le tri.
- **L’appareil photo** permet de saisir une catégorie et de choisir une
  couverture. Importez une image PNG, JPEG ou WebP de 8 Mo maximum.
  Vérifiez le cadrage avant d’enregistrer. **Suivre le thème** rétablit
  le paysage de l’application. La couverture ne change pas l’icône en jeu.
- Avec plusieurs serveurs, recherchez un nom, une version, un logiciel,
  un port ou une catégorie. Combinez la recherche avec les favoris, la
  catégorie et l’état. Sur petit écran, **Filtres et tri** ouvre ces options.

Le tableau de bord propose de rouvrir le dernier serveur consulté dans ce
navigateur. La date correspond à l’ouverture de la fiche, même si le serveur
était arrêté. Sans historique, l’accueil privilégie un favori ou le serveur
unique. **Démarrer** ne lance le serveur qu’après un clic. Si une ouverture
Internet est demandée, ouvrez d’abord la fiche pour vérifier les accès.

Les choix de la bibliothèque restent dans le navigateur, y compris les
images recadrées. Ils ne suivent pas un transfert de serveur. Dans
**Paramètres > Confidentialité**, désactivez **Mémoriser les serveurs
consultés** pour suspendre et masquer l’historique. **Effacer mes choix**
retire aussi les favoris, les catégories et les couvertures après confirmation.
Vos mondes restent intacts.

## Gérer un serveur

Les commandes de démarrage, d’arrêt, de redémarrage et d’export se trouvent
à côté du nom du serveur. L’arrêt forcé et la suppression demandent de
confirmer le nom. En cas de plantage, le diagnostic apparaît avant les onglets.

Quand le serveur tourne, les mesures s’affichent sous sa configuration.
Sur téléphone, touchez les chiffres pour voir le détail et mesurer les TPS.
Le raccourci en haut à droite mène aux réglages d’accès et de pré-génération
du monde. Sur grand écran, ces outils se trouvent à droite de l’onglet actif.

- **Console** affiche les journaux et permet de rechercher une ligne ou
  d’envoyer une commande. Si le navigateur le permet, le bouton à droite
  de la recherche passe en plein écran. Appuyez sur Échap pour en sortir.
- **Joueurs** regroupe les joueurs connectés, la liste blanche, les opérateurs
  et les bannissements. Les listes restent consultables après l’arrêt.
- **Statistiques** : records, classement et fiche de chaque joueur.
- **Mondes** indique le monde du prochain démarrage et permet de dupliquer
  un monde local ou d’importer une carte Java.
- **Diagnostic** dit si le jeu suit le rythme, garde les ralentissements et
  signale les anomalies. Il est décrit [plus bas](#diagnostic-dun-serveur).
- **Sauvegardes** : manuelles ou programmées, téléchargement et
  restauration vérifiée.
- **Plugins** (Paper) ou **Mods** (Fabric, NeoForge, Forge), **Datapacks** :
  catalogues Modrinth et Hangar, installations vérifiées, mises à jour
  proposées.
- **Fichiers** : gestionnaire limité au dossier du serveur.
- **Réglages** : configuration, icône, message d'accueil, fiabilité (relance
  après un plantage, redémarrage quotidien, démarrage avec MineControl) et
  `server.properties`.

La mémoire affichée correspond à tout le processus Java. Le plafond configuré
avec `Xmx` concerne son tas. Le processus peut donc dépasser le chiffre
configuré, même quand le tas respecte sa limite.

## Diagnostic d'un serveur

L'onglet **Diagnostic** commence par une phrase : le serveur suit le rythme, il est
à la limite, ou il ralentit. La barre en dessous montre combien de temps prend un pas
du jeu, en moyenne et dans les moins bons moments (P95, P99), face aux 50 ms prévues.

- **Anomalies** : ce que MineControl a trouvé d'anormal, avec quoi faire.
- **Mémoire de Java** : utilisée, réservée et maximale.
- **Ralentissements** : les 30 derniers jours, avec les joueurs et les jeux du moment.
- **Historique** : processeur, mémoire, joueurs, TPS et durée des pas.
- **Mesures avancées**, à afficher si besoin : les morceaux de monde chargés et leurs
  entités, les arènes des mini-jeux, le temps de réveil des cartes, et les nettoyages
  de la mémoire.
- **Versions installées**, et sur un serveur de mini-jeux, le journal de ses mises à jour.
  **Vérifier les fichiers** les compare à ceux de MineControl. **Revenir à la version
  précédente** la remet, serveur arrêté, sans toucher au monde ni aux scores.

**Régler** permet de couper le diagnostic, de choisir la fréquence des mesures et ce qui
compte comme un ralentissement. Une mesure que MineControl ne connaît pas est
« non disponible », avec la raison : ce n'est jamais un zéro inventé.

Les mesures en direct demandent un serveur Paper récent. Elles passent par RCON, que
MineControl ouvre pour cette machine seulement, avec un mot de passe refait à chaque
démarrage. Si vous avez réglé votre propre RCON, MineControl n'y touche pas. Un
serveur déjà en marche est mesuré à partir de son prochain démarrage.

## Accès à distance

Pour utiliser MineControl depuis votre téléphone ou un autre PC, ouvrez la
page « Accès à distance » et suivez les 5 étapes :

1. choisissez un mot de passe ;
2. installez [Tailscale](https://tailscale.com/download) sur ce PC
   et sur l'autre appareil ;
3. connectez-vous à Tailscale, avec le même compte sur les deux ;
4. cliquez sur « Activer l'accès à distance » ;
5. ouvrez l'adresse affichée sur l'autre appareil, puis entrez le mot de
   passe.

MineControl n'est jamais ouvert à tout Internet : seuls vos appareils
Tailscale y accèdent, en HTTPS, avec le mot de passe. L'accès est désactivé
par défaut, et ses réglages ne se changent que depuis ce PC. Le PC doit
rester allumé avec MineControl lancé.

Une console distante se ferme à la déconnexion ou à l’expiration de sa
session. Changer le mot de passe ou désactiver l’accès à distance ferme
les consoles distantes ouvertes. Les serveurs continuent de tourner.

## Vérifier et restaurer ses sauvegardes

Téléchargez régulièrement une copie sur un autre disque. Une sauvegarde
contient aussi les réglages des plugins, qui peuvent inclure des clés
privées. Les nouvelles archives excluent le secret de gestion généré par
MineControl. Les archives antérieures restent inchangées.

Pour restaurer, arrêtez le serveur et confirmez son nom. MineControl
contrôle l’archive et sauvegarde d’abord le dossier actuel. Si une lecture
échoue, vérifiez les permissions et l’espace disponible avant de réessayer.
Si l’application se ferme pendant le remplacement des dossiers, relancez-la
avec le même profil. Elle rétablit l’ancien dossier si le remplacement
était encore incomplet. Si deux dossiers temporaires d’une ancienne version sont impossibles
à identifier, MineControl les conserve dans `.recovery-…` sous le dossier
des serveurs. Conservez ces fichiers pour une récupération manuelle.

## Jouer avec des amis

Dans l’onglet « Joueurs », activez la liste blanche puis ajoutez votre pseudo
et ceux de vos amis. La carte « Jouer avec des amis » signale une liste active
mais vide. Elle se met à jour après chaque modification, sans recharger la page.

Cochez ensuite « Ouvrir sur Internet ». La box ouvre le port
du jeu par UPnP pendant que le serveur tourne. Vos amis saisissent
l’adresse affichée dans Minecraft, sous « Multijoueur », « Ajouter un serveur ».

Si MineControl ne peut pas confirmer la liste blanche, l’ouverture
exige un accord explicite. Dans « Ouvrir sans liste blanche ? », cliquez sur
« Annuler » pour garder le port fermé. Si vous autorisez l’accès public,
des inconnus pourraient se connecter.
Cet accord persiste entre les redémarrages. Décochez l’option pour le retirer.

Sans cet accord, MineControl vérifie régulièrement la configuration et
demande la fermeture du port si la liste blanche disparaît. Si la box
ne confirme pas la fermeture, vérifiez la règle dans l’interface de la box.
Les redirections manuelles restent sous votre contrôle.

- L'UPnP doit être activé dans l'interface de la box (souvent dans Réseau
  ou NAT).
- Une connexion sans adresse publique (connexion partagée, 4G/5G) ne permet
  pas à vos amis de vous rejoindre directement : la carte le signale.
- Le bouton « Autoriser dans le pare-feu Windows » ajoute la règle du
  serveur, après la confirmation de Windows.

## Écrire dans un salon Discord

La carte « Discord », sur la page d'un serveur, relie un salon à ce serveur :

1. Sur Discord, ouvrez les paramètres du salon, puis « Intégrations » et
   « Webhooks ». Créez un webhook : son nom et son image seront ceux des messages.
   Copiez son lien.
2. Dans MineControl, cliquez sur « Relier un salon », collez le lien, puis
   « Relier le salon ».

Choisissez ensuite ce que MineControl écrit :

- **État du serveur** : un seul message, tenu à jour. Il dit si le serveur est ouvert
  ou fermé et depuis quand, combien de joueurs y sont, et les mini-jeux en cours. Il
  n'envoie pas de notification. Épinglez-le, ou réservez-lui un salon.
- **Résultats de la soirée**, sur un serveur de mini-jeux : le classement, publié
  quand plus personne n'est connecté depuis cinq minutes, ou quand vous cliquez sur
  « Nouvelle soirée ». Si la soirée reprend, le même message est corrigé.
  « Publier les résultats » les envoie tout de suite.

Gardez ce lien secret : il permet à n'importe qui d'écrire dans le salon.
MineControl ne l'affiche plus après l'avoir enregistré. S'il a circulé, supprimez le
webhook sur Discord et créez-en un autre. Personne ne peut commander le serveur
depuis Discord.

Le message d'état ne change que si MineControl tourne. Après une coupure de
courant, il reste sur « Ouvert » jusqu'au prochain démarrage de MineControl.

## Statistiques des joueurs

L'onglet « Statistiques » d'un serveur montre ce que Minecraft compte pour
chaque joueur : records (le plus présent, le mineur, le chasseur…),
classement trié par colonne, et la fiche de chaque joueur avec toutes ses
statistiques en français et son temps de jeu jour après jour. Les périodes
« Ce mois-ci » et « Cette semaine » s'appuient sur une photo prise chaque
jour ; elles se remplissent à partir de l'installation de cette version.
Minecraft met ses chiffres à jour environ toutes les 5 minutes.

## Datapacks

L'onglet « Datapacks » de chaque serveur (Minecraft 1.13 ou plus, Vanilla
compris) cherche des datapacks sur Modrinth et les installe dans le dossier
du monde, après vérification. Serveur lancé, « Appliquer maintenant »
recharge les datapacks sans déconnecter les joueurs. Ceux qui changent la
génération du monde sont signalés : ils ne touchent que les zones jamais
explorées et demandent un redémarrage. Installés avant le premier démarrage,
ils s'appliquent à tout le monde.

## Serveur optimisé

À la création, « Serveur optimisé (recommandé) » est coché : MineControl
installe des mods de performance (Lithium, FerriteCore, Krypton, ModernFix
selon le logiciel) qui rendent le serveur plus fluide et plus léger sans
changer le jeu, et règle une distance d'affichage de 12. Un serveur Vanilla
devient « Vanilla optimisé » : il tourne sur Fabric, mais vos amis se
connectent avec le launcher officiel, sans rien installer.

## Pré-générer le monde

À la création, « Pré-générer le monde (recommandé) » est coché (sauf Vanilla
pur) : MineControl installe Chunky et, si vous avez accepté le CLUF, démarre
le serveur environ une minute pour générer le monde autour du spawn (bouton
« Passer » pour écourter). Ensuite, le reste de la zone (2 000 blocs par
défaut, environ 0,7 Go) est généré quand personne ne joue, et se met en
pause dès qu'un joueur se connecte. La carte « Pré-génération du monde » de
la page du serveur montre la progression et permet de changer la zone ou de
mettre en pause.

## Créer un Fallen Kingdom

Dans « Nouveau serveur », onglet « Survie », choisissez la carte « Fallen
Kingdom ». Choisissez
le combat : « Récent », « Récent, combat 1.8 » (sans temps de recharge, pour
tout le monde) ou « Ancien (1.8.8) ». Avec ce dernier, les joueurs se
connectent en 1.8.8 ou 1.8.9. MineControl installe Paper,
le plugin FallenKingdom et, si besoin, OldCombatMechanics.

Choisissez la version, le nom, la mémoire, le mode de jeu et le message
d’accueil. **Options avancées** regroupe le port, la difficulté et Java.
Lisez et acceptez vous-même l’EULA avant le premier démarrage. Le serveur
est créé sans équipe et la liste blanche est activée.

Ouvrez **Fallen Kingdom** dans la fiche du serveur. Dans **Carte**,
indiquez le nombre de joueurs prévus (2 à 40, hors maître du jeu) et
le nombre d’équipes (2 à 10), puis cliquez sur **Valider le format**.
Le maître du jeu bénéficie d’une place supplémentaire une fois enregistré.
La carte générée par défaut mesure 1 300 blocs de côté à dix joueurs.

#### La carte de MineControl

**Hanami, les cinq jardins** est affichée en premier, de 2 à 5 équipes. Rien
ne s’installe sans votre clic sur **Installer cette carte**, serveur arrêté.
Elle existe pour Minecraft 1.8.8 et pour Minecraft 1.20 ou plus récent.

- Cinq camps de rayon 15, un par pétale de l’île. Chaque équipe reçoit celui
  de sa couleur : bleu au nord, rouge, vert, jaune et violet dans le sens des
  aiguilles d’une montre. Vous pouvez échanger deux bases dans **Bases**.
- La bordure (1 000 blocs) et les bases sont déjà réglées. Il reste à les
  poser en jeu avec **Parcourir les bases**, comme sur toute carte.
- Chaque jardin a son gouffre et sa mine, avec des rampes, des escaliers et
  des puits pour descendre et remonter. Le portail du Nether
  est dans le tronc du grand arbre, au centre. Celui de l’End est tout en
  bas : prenez l’escalier en colimaçon qui part de la même salle.
- Les grottes ont plusieurs étages. On en ressort toujours à pied ou par une
  cascade, sans poser de bloc. Les diamants sont dans les plus profondes, et
  chaque jardin montre autant de minerais que les autres.
- Les grottes passent aussi sous les camps, sous la couche 42. Il reste 26
  blocs de roche pour la salle des coffres. En creusant plus bas, une équipe
  rejoint le réseau et ses minerais.
- Le portail du Nether mène à une grotte fermée par de la bedrock : personne
  ne part explorer. Cinq ponts y conduisent à cinq temples, avec un
  spawner à blazes chacun, et à cinq jardins de verrues du Nether (81
  plants chacun). Le jour d’ouverture se règle dans les règles du jeu.
- Les blazes ne s’accumulent pas : un temple s’arrête à trois environ, et
  d’autres reviennent quand on les tue.
- Derrière chaque camp, hors de la base, un enclos contient un spawner à
  vaches et un spawner à poules, pour la nourriture, le cuir et les flèches.
- Un spawner se casse à la pioche, et rien ne l’empêche : prévenez les
  joueurs, ou laissez-en faire une stratégie.
- Une carte déjà installée ne change pas quand MineControl est mis à jour :
  réinstallez-la pour avoir la dernière version.
- 48 coffres vides attendent d’être déclarés. Leur liste est dans
  **Événements**.
- Avec Minecraft 26.1 ou plus récent, le premier démarrage attend 30 secondes
  de plus : Paper range le monde dans ses nouveaux dossiers.

#### Les cartes des autres auteurs

Les suggestions classent les cartes par nombre de bases. S’il y a plus de bases que d’équipes, choisissez
les emplacements utilisés et vérifiez l’équilibre en jeu. Les fiches
suivantes décrivent le format prévu par leurs auteurs.

| Équipes | Carte | Indication de l’auteur |
| --- | --- | --- |
| 2 | [Oldschool](https://endorah.net/fallen-kingdoms-oldschool/) | Endorah, 3 contre 3, Minecraft 26.3 |
| 2 | [Flying Island](https://forum.minecraft-france.fr/threads/map-fallen-kingdoms-flying-island-2-equipes.30489/) | patfrance, îles flottantes |
| 3 | [Fallen Kingdoms VIII](https://endorah.net/fallen-kingdoms-viii/) | Endorah, village central |
| 4 | [Angel Kingdoms](https://www.planetminecraft.com/project/map-fallen-kingdoms-4-quipes-768-x-768/) | ChatMaleOooow, 768 × 768 blocs |
| 5 | [GFight Invitational](https://endorah.net/fk-gfight-invitational/) | Endorah, temple maya |
| 10 | [Fallen Kingdoms X](https://endorah.net/fallen-kingdoms-x/) | Endorah, bases en cercle |

### Avant le départ

1. Dans **Carte**, conservez le monde actuel ou choisissez un terrain,
   serveur arrêté. **Installer** tente le téléchargement chez l’hébergeur
   de l’auteur, vérifie le ZIP et active une nouvelle copie. Vérifiez la
   compatibilité de la carte avec votre version. Si le lien exige une
   connexion, un autre format ou une intervention, passez par **Site de
   l’auteur**, préparez un ZIP contenant le monde puis utilisez **Importer
   une carte** et **Choisir**. Le monde précédent reste dans la liste.
   Pour une autre répartition, validez le nouveau format. Si vous réduisez
   la capacité, retirez les équipes en trop avant d’installer la carte.
2. Dans **Équipes**, donnez un nom et une couleur à chaque équipe puis
   utilisez **Ajouter une équipe**. Vous pouvez aussi créer un ensemble
   vide avec les noms par défaut. Indiquez votre pseudo de maître du jeu
   et enregistrez. Il peut aussi jouer : ajoutez-le à la main dans une
   équipe, le tirage au sort le laisse de côté. Sans équipe, il porte le titre
   « ♛ MAÎTRE DU JEU » (« ♛ MAÎTRE » avant Minecraft 1.13) au-dessus de la tête et dans la
   liste des joueurs. MineControl transmet les commandes à
   FallenKingdom quand vous cliquez sur **Préparer**.
3. Dans **Bases**, vérifiez les plateformes reconnues. **Utiliser les
   bases** enregistre les centres et les rayons proposés. Sélectionnez une
   équipe pour zoomer et choisissez un autre site pour échanger deux bases.
   Vous pouvez corriger le rayon ou cliquer sur un autre centre. Voir les
   détails ci-dessous. La pose en jeu se fait à l’étape 6.
4. Dans **Joueurs**, collez les pseudos dans **Répartition rapide**.
   Serveur démarré, **Ajouter à la liste blanche** active la liste si
   nécessaire et y ajoute les pseudos saisis, les équipes et le maître du
   jeu. Vérifiez les ajouts confirmés. Choisissez l’équipe de chacun dans
   la liste ou utilisez **Répartir la liste** pour alterner les équipes.
   Pour un tirage au hasard, enregistrez puis cliquez sur **Répartir au
   hasard**. Le tirage inclut les joueurs de la liste blanche, sauf le
   maître du jeu. Contrôlez les anciens participants.
5. Dans **Règles**, choisissez Classique, Rapide ou votre propre calendrier.
   Les modèles règlent les jours du PvP, du Nether, des assauts et de l’End
   ainsi que la durée du jour. Vérifiez aussi les règles de capture, les
   pauses automatiques et le combat. Un champ vide garde la valeur du plugin, affichée en gris
   avec la mention « valeur du plugin ». Le préfixe du chat, les blocs
   autorisés, les potions interdites et les réglages de la salle des coffres
   sont affichés en lecture seule.
   Enregistrez à l’arrêt ou appliquez en jeu. Les règles enregistrées à
   l’arrêt sont envoyées une fois le serveur prêt.
6. Démarrez le serveur puis utilisez **Préparer**. Les coches confirment
   l’envoi des commandes. Vérifiez leurs réponses dans la console. Connectez
   le maître du jeu après son ajout à la liste blanche. Dans **Bases**, cliquez sur **Parcourir les bases**. Après chaque téléportation,
   restez au centre, main vide pour éviter la construction de murs. Cliquez
   sur le lien du chat. Quand Paper journalise cette commande, MineControl
   enchaîne avec le centre suivant. Vérifiez le résultat dans le chat.
   **Arrêter le parcours** interrompt la suite des téléportations.
7. Dans **En jeu**, utilisez les liens privés pour les salles des coffres
   ou l’inventaire de départ. Chaque lien doit être
   validé par le maître du jeu dans Minecraft. **Annonce pour les joueurs**
   prépare un texte à copier avec les équipes et le calendrier enregistrés.
   Il ne contient ni adresse du serveur ni coordonnées des bases.

### Lire la carte et corriger une base

- Faites glisser la carte pour l’explorer. Zoomez avec la molette, deux
  doigts ou les boutons **+** et **−**. **Vue d’ensemble** (touche **0**)
  revient au cadrage initial. Le nord est en haut. Les numéros suivent
  l’ordre des équipes. Le trait discontinu indique la bordure quand
  elle est dans le cadre. Les carrés bruns repèrent les coffres à crocheter
  dans **Événements**.
- La carte représente la surface du monde principal au dernier enregistrement.
  L’eau, les chemins, les bâtiments et le relief dépendent des blocs lus.
  Les couleurs sont approximatives.
  Utilisez **Relire la carte** après une construction ou un changement du
  monde sur le disque. La lecture couvre au maximum 2 048 × 2 048 blocs.
- La détection cherche des plateformes carrées de même taille. Vérifiez
  les propositions, une toiture peut ressembler à une base. Quand il y a
  davantage de sites que d’équipes, les sites éloignés sont privilégiés.
  Les cercles pointillés montrent les emplacements inutilisés.
- Pour une forme irrégulière ou un plan différent, choisissez **Garder mon
  plan** ou **Ajuster les centres** si ce bouton apparaît. Sélectionnez une
  équipe puis cliquez sur le terrain ou utilisez les flèches (Maj pour dix
  blocs). **Réglages manuels et pose individuelle** permet de corriger les
  coordonnées ou le rayon. Une plateforme de 31 × 31 a un rayon de 15.
  Enregistrez avant la pose. Si une carte est en attente, confirmez aussi
  sa capacité et sa bordure dans le panneau du monde, serveur arrêté.
- Si le terrain est absent ou illisible, le plan reste utilisable. Pour
  un monde généré, **Rapprocher les bases du groupe** et **Répartir en
  cercle** calculent des positions autour du groupe ou de l’origine.
- Si Paper ne journalise pas la commande, si le plugin la refuse, si vous
  voulez un mur ou si le parcours s’interrompt après deux minutes sans
  clic reconnu, utilisez **Aller à la base** pour chaque équipe concernée.
  Les anciennes versions peuvent décaler la téléportation de surface.
  Vérifiez la position avant de cliquer.
- Pour un mur, indiquez le bloc dans **Bloc du mur**. Le plugin pose seulement
  la première rangée sur le tour de la base. Sur 1.8.8, les blocs ont leur
  ancien nom (`smooth_brick`, `wood`) et une variante s’écrit `stained_clay:14`.

### Protéger la carte avant la partie

Dans **Carte**, la case **Protéger la carte avant la partie** est cochée au départ. Tant que la partie n’est pas lancée, et
après son arrêt, les joueurs passent en mode aventure : ils visitent, mais ne cassent et ne posent rien. Même un
joueur en créatif y passe à son arrivée. Seul le **maître du jeu** garde son mode, pour poser les coffres : choisissez-le
avant de préparer la carte. Au lancement, tout redevient normal. Décochez la case pour construire à plusieurs.

### Repartir du terrain ou d’une sauvegarde

Ouvrez **Carte**, puis **Sauvegarder, restaurer ou réinitialiser**.

- Pour une nouvelle carte importée, MineControl conserve le terrain initial
  dans le dossier des sauvegardes. Pour un monde généré ou importé avant
  cette version, arrêtez le serveur et utilisez **Mémoriser le terrain actuel**
  une fois. Vous ne pouvez pas reconstituer un état antérieur à cette opération.
- **Reprendre la carte d’origine** demande le nom du serveur puis ouvre une
  copie intacte dans un nouveau dossier. Le monde précédent reste disponible.
  Les données du plugin sont conservées. Terminez la partie précédente et
  vérifiez le plan des bases avant de jouer. Prévoyez de l’espace disque pour
  la référence et les copies.
- **Sauvegarder la partie** enregistre le serveur entier. Nommez par exemple
  la sauvegarde « Bases prêtes ». Pour que les fichiers du plugin soient
  à jour, arrêtez proprement le serveur avant l’opération. Sélectionnez un
  point de reprise, recopiez le nom du serveur et utilisez **Restaurer le
  serveur** à l’arrêt. Cette action remplace tous ses mondes. Une copie de
  sécurité précède la restauration. Les nouvelles sauvegardes locales
  contiennent aussi le format, les équipes, les règles et les plans FK
  enregistrés dans MineControl. Les anciennes archives n’ont pas cet état.

### Préparer et remplir les coffres à crocheter

1. Posez un coffre simple dans le monde principal et visez-le. Dans
   **Événements**, choisissez le jour d’ouverture, la durée de crochetage en
   secondes et un nom sans espaces, puis cliquez sur **Envoyer le lien**.
   Cliquez sur le lien reçu par le maître du jeu. Un opérateur peut aussi
   taper `/fk chests add 2 30 CoffreJour2`. Vous pouvez préparer les coffres
   avant le début de la partie.
2. FallenKingdom enregistre le coffre dans sa sauvegarde quelques instants
   plus tard. Il apparaît alors sur la carte d’**Événements** et dans la liste
   **Coffres déclarés**, avec son nom, son jour, sa durée et ses coordonnées.
   Sur la carte Hanami, ouvrez **48 emplacements prévus sur cette carte** :
   **Y aller** place le maître du jeu devant un coffre déjà posé, le regard
   dessus, et **Nommer** remplit le nom. Il reste à envoyer le lien.
3. **Se téléporter** place le maître du jeu sur le coffre. **Ouvrir** (ou un
   clic sur le coffre de la carte) affiche ses 27 cases comme en jeu. Le
   serveur doit tourner en Minecraft 1.17 ou plus récent et la zone du coffre
   doit être chargée : si aucun joueur n’est à proximité, téléportez-vous
   puis rouvrez le coffre.
4. Choisissez une case, une quantité, puis un objet dans le sélecteur (recherche
   et catégories), ou glissez l’objet sur une case. Un clic droit vide une case.
   Cliquez sur **Enregistrer**. Si le coffre a changé en jeu depuis
   l’ouverture, MineControl refuse la modification. Les objets enchantés,
   renommés ou personnalisés sont protégés et restent tels quels.
   Après l’envoi, MineControl relit les 27 cases et vérifie leur contenu.
   Si la vérification échoue, certaines cases ont pu être modifiées.
   Cliquez sur **Relire** avant de corriger les cases concernées.

Les noms et les icônes des objets viennent du client Minecraft installé sur ce
PC (launcher officiel ou Modrinth), dans la même version que le serveur.
MineControl n’en distribue aucun. Sans ce client, saisissez l’identifiant
de l’objet, par exemple `golden_apple`.

MineControl ne crée pas de coffre admin dans une base. L’exclusion de ce
coffre du calcul de la salle des coffres n’est pas garantie.

### Suivre les joueurs et les rejoindre

Ouvrez **En jeu**. Pendant une partie en cours ou en pause, le serveur ouvre
directement ce panneau quand vous revenez dans Fallen Kingdom.
La liste affiche les joueurs connectés et leur équipe enregistrée. Choisissez
une équipe dans le filtre pour isoler ses membres.

- **Rejoindre** demande au serveur de téléporter le maître du jeu vers le
  joueur choisi. Les deux comptes doivent être connectés. Cette action est
  disponible même sans le suivi des positions.
- **Suivre en direct** interroge Minecraft toutes les trois secondes sur
  Java 1.16 et plus récent. Les coordonnées sont visibles dans la console
  et les journaux du serveur. Pensez-y avant de partager votre écran.
- Sur la carte du monde principal, cliquez sur un joueur ou sur le viseur
  à côté de son nom pour centrer la vue. La carte montre le dernier terrain
  enregistré. Les joueurs du Nether et de l’End restent dans la liste avec
  leur dimension. Une position absente ou illisible ne produit aucun point.
- Cliquez sur un coffre pour l’ouvrir ou sur **Coffres** pour accéder à sa
  fiche dans **Événements**. Les annonces restent accessibles sous la carte.
- **Arrêter le suivi** retire les repères. Quitter **En jeu** arrête aussi
  les demandes de positions de ce panneau.

### ATH et annonces

Dans **En jeu**, cliquez sur **Appliquer le modèle** : il remplace le tableau
des scores de tous les joueurs, sans lien à valider. Il montre le jour et
l’heure, l’équipe, les kills et les morts, la distance et la direction de la
base, puis l’ouverture du PvP, des assauts, du Nether et de l’End. Avant le
lancement, le plugin affiche à la place les équipes et les règles. Un joueur
déjà connecté voit le nouveau titre à sa prochaine connexion.

Pour changer une seule ligne, utilisez le chiffre rouge affiché à sa droite en
jeu (0 est tout en bas). Sur une version récente, il apparaît dans l’éditeur du
plugin. **Remettre le tableau du plugin** revient au tableau d’origine.

Dans **En jeu** ou **Événements**, choisissez la couleur du préfixe et envoyez une annonce
au chat de tous les joueurs. Pour annoncer automatiquement les étapes,
enregistrez les jours dans **Règles** puis cochez **Annoncer les étapes du
calendrier** à chaque démarrage du serveur. L’annonce dépend du jour observé
et des règles enregistrées. Une commande de règle refusée par le plugin
peut créer un écart avec ce calendrier. Vérifiez les réponses en console.

### Lancer et rejouer

**Lancer** demande au moins deux équipes avec un joueur dans chacune.
Si vous avez validé un format, respectez le nombre d’équipes et le plafond
de joueurs. Après une modification de la répartition ou du plan, cliquez à
nouveau sur **Préparer**. Les équipes dont le nom reste identique sont
conservées. Vérifiez les réponses du plugin avant de lancer.
MineControl crée la sauvegarde « Avant la partie » puis demande au plugin
de démarrer. En cas d’échec de la sauvegarde ou de redémarrage du serveur
pendant celle-ci, la demande n’est pas envoyée.

Entre la sauvegarde et le départ, MineControl charge les alentours de chaque
base par petits morceaux, pour que le serveur n’ait pas à tout charger au
moment de la téléportation. L’avancement s’affiche (« Bases prêtes : 2/4 ») et
**Lancer sans attendre** démarre tout de suite. Une minute après le départ,
ces zones sont libérées. Si des chunks ne sont pas encore générés, cliquez
sur **Générer maintenant** avant l’arrivée des joueurs. Les joueurs
reçoivent et affichent toujours la carte sur leur propre PC.

Sur Minecraft 1.8.8, seul le terrain manquant est généré avant le départ. Les
versions 1.11 à 1.13 n’ont pas cette préparation.

Le plugin confirme aussitôt le lancement, puis chaque ordre. **Pause**
nécessite une partie en cours, **Reprendre** une partie en pause. Un
lancement ou un arrêt tapé en jeu par un opérateur est suivi de la même façon.
Le jour, lui, vient de la sauvegarde du plugin, écrite toutes les cinq
minutes. Un serveur arrêté ou en panne affiche le dernier état sauvegardé
à titre historique.

**Arrêter la partie** laisse le serveur en marche. Avant de lancer la
suivante, redémarrez-le : après une partie arrêtée, le plugin ne sauvegarde
plus rien jusqu’au redémarrage. Le jour et les salles des coffres capturées
resteraient inconnus, et un plantage ramènerait l’ancienne partie.

Pour **Rejouer sur la même carte**, arrêtez le serveur et confirmez son nom. La restauration
remplace le dossier complet, y compris les autres mondes. Une sauvegarde de
sécurité est créée avant le remplacement. Attendez la fin de la restauration
et vérifiez les équipes, les bases et les règles avant de relancer. Si cette
sauvegarde contient encore une partie plus ancienne, MineControl l’arrête au
démarrage du serveur.

### Lire le bilan

**Bilan** montre les kills et les morts de chaque joueur pendant la partie,
puis garde les scores des parties terminées. Il suffit d’arrêter la partie,
depuis l’application ou en jeu.

Le plugin ne désigne pas de gagnant. Choisissez l’équipe vous-même ; si toutes
les autres salles des coffres ont été capturées, MineControl vous l’indique.
**Annoncer dans le chat** donne ensuite le gagnant, le meilleur tueur et les
kills par équipe à tous les joueurs.

- Les scores viennent de la sauvegarde du plugin, complétée par les morts lues
  dans la console. Une salle capturée n’apparaît qu’à la sauvegarde suivante,
  cinq minutes au plus.
- Une partie arrêtée avant la première mort et la première sauvegarde n’a pas
  de bilan.
- Si le serveur s’arrête pendant une partie, elle reprend au prochain
  démarrage. Si elle était finie, cliquez sur **Garder ce bilan**.
- L’export d’un serveur ne contient pas ses bilans.

## Créer un serveur de mini-jeux

Dans « Nouveau serveur », ouvrez l'onglet « Mini-jeux ». La page montre les vingt-cinq
jeux inclus, rangés par catégorie. Cliquez sur un jeu pour lire ses règles.

| Catégorie | Jeux | Joueurs |
|---|---|---|
| PvP | BedWars, Rush, Shiro, Hikabrain, The Towers, Gun Game, Bataille de peinture, Vol de bannière | 2 à 20 |
| Élimination | TNT Run, Spleef, Dé à coudre, Block Party | 2 à 20 |
| Parcours | Jump, Course de bateaux, Dropper, Course en élytres | 1 à 20 |
| Mystère | Hide and Seek (dès 2), Murder (dès 4), Loup-garou (dès 6), Hanako (dès 1), Kamikakushi (dès 1), L'imposteur (dès 4) | jusqu'à 20, 8 pour Hanako et Kamikakushi, 12 pour L'imposteur |
| Création | Build Battle (dès 3), Pictionary (dès 2), Téléphone dessiné (dès 3) | jusqu'à 20, 8 pour Téléphone dessiné |

MineControl choisit la version de Minecraft et installe Paper et les plugins
nécessaires. Réglez le nom, la mémoire et le nombre de joueurs, puis lisez et
acceptez vous-même l'EULA.

Au premier démarrage, le hub et les arènes se dessinent en deux à trois minutes.
Attendez ce moment avant d'inviter vos amis. À la connexion, Minecraft propose un
petit pack de textures (moins de 5 Mo, sons compris) pour l'affichage et les menus.
Il est nécessaire pour jouer.

Le hub et les jeux font partie du monde du serveur : MineControl refuse de le
remplacer par un monde qui ne les contient pas.

### Choisir un jeu

La **boussole** ouvre l'accueil, tout comme la commande `/jeux`. Il montre ce qui vous sert maintenant, et rien d'autre :

- les parties qui attendent des joueurs, d'abord celles où il en manque le moins, puis celles en cours ;
- les **joueurs connectés** et leur jeu : un clic gauche vous emmène dans leur partie, un clic droit la regarde ;
- vos jeux **favoris** et les derniers joués (**Récents**), chacun avec sa page ;
- des jeux à découvrir, tant que vous n'avez ni favori ni partie.

À gauche, des onglets restent toujours au même endroit : l'accueil, puis une page par catégorie, avec huit jeux à la fois. Les
flèches du bas changent de page quand une catégorie en a plusieurs.

| Geste sur un jeu | Effet |
|---|---|
| Clic gauche | voir le jeu : sa carte, ses règles, qui attend, et le bouton **Jouer** |
| Maj + clic gauche | jouer tout de suite |
| Clic droit | regarder |
| Touche **F** (échanger les mains) | ajouter aux favoris, ou retirer |

Une partie affichée sous « En ce moment » se rejoint d'un simple clic gauche. Avec Maj, un jeu qui a plusieurs cartes ou plusieurs tailles d'équipes
vous met avec les joueurs qui attendent s'il n'y a qu'un seul endroit possible, avec une place pour tout votre groupe. Sinon, sa fenêtre s'ouvre et vous choisissez.

**Retour** revient à la dernière page vue, **Accueil** à l'accueil. **Hasard** propose un jeu où votre groupe entier peut entrer.
Favoris et derniers jeux sont à vous seul : ils restent après une déconnexion, un redémarrage ou une mise à jour. Dix-huit favoris au plus.

Au hub, vous arrivez au milieu d'une **grande place** : tous les jeux sont autour de vous, tournés vers le centre. Chaque catégorie a son
côté, avec son nom au-dessus et sa couleur au sol. Le bouton **Y aller** d'une page de la boussole vous y emmène directement.

Devant chaque côté, un **guide** dit combien de joueurs sont dans sa catégorie et ouvre sa page : Takeshi le samouraï (PvP), Kage le
ninja (Élimination), Saigyô le moine voyageur (Parcours), Byakko le kitsune (Mystère), Takumi l'artisan (Création). Près de lui, une **vitrine**
présente ses jeux l'un après l'autre : un clic ouvre celui qu'elle montre.

| Catégorie | Côté | Ce que vous y trouvez |
|---|---|---|
| Élimination | au nord, à gauche, face à votre arrivée | TNT Run, Spleef, Dé à coudre, Block Party |
| Création | au nord, à droite | Build Battle, Pictionary, Téléphone dessiné |
| PvP | à l'ouest | BedWars, Rush, Shiro, Hikabrain, Gun Game, Bataille de peinture, Vol de bannière, et The Towers dans sa petite tour |
| Mystère | à l'est, devant les arbres pâles | Hanako dans la vieille école, Kamikakushi dans la petite gare, Loup-garou, Murder, Hide and Seek, L'imposteur |
| Parcours | au sud | la course de bateaux et son ponton, le Dropper dans le vieux puits, le Jump, la course en élytres |

Les petits jardins avec deux bancs sont les places des prochains jeux. Aux quatre coins, derrière la rivière, vous attendent la pagode, la
maison de thé, un jardin zen et le bassin aux cristaux.

Vous pouvez aussi vous promener, avec un double saut, et cliquer sur un portail. Les opérateurs
n'ont pas le double saut : ils y volent, comme en mode créatif. Personne ne peut casser ni poser un
bloc dans le hub, même un opérateur en mode créatif. En haut de l'écran, le hub
indique seulement les jeux où quelqu'un joue. La liste des joueurs (touche Tab) dit où est
chacun : au hub, en attente d'un jeu, en jeu ou en train de regarder.

La partie démarre une vingtaine de secondes après l'arrivée d'assez de joueurs, dix
pour une course, et renvoie tout le monde au hub à la fin. Pour partir avant, faites un
clic droit avec le lit de votre barre ou tapez `/hub`.

Pour refaire la même carte, cliquez sur **[Rejouer]** dans le chat à la fin de la partie, ou
tapez `/rejouer`. Si tout le monde le demande, la nouvelle partie se prépare aussitôt. Sinon,
vous y retournez dès que les autres sont sortis. La commande marche aussi depuis le hub.

Cinq jeux ont plusieurs cartes, et une fenêtre vous laisse choisir :

| Jeu | Cartes |
|---|---|
| Dropper | Puits, Abysses, Festin, Forge, Cosmos, Manoir |
| Jump | Ascension, Falaise, Squelette |
| Course de bateaux | Jardin de glace, Mont Fuji, Nuit des lanternes, Cratère de l'oni, Palais sous la mer, Voie lactée |
| Course en élytres | Vallée, Mer du dragon, Gorge des érables, Néo-Edo, Jardin du géant, Royaume de Yomi |
| Hide and Seek | Village, Port, Maudit |

Une lanterne montre les cartes où quelqu'un joue déjà. Un clic gauche y entre, un clic
droit regarde, et **Hasard** choisit une carte libre. L'étoile met le jeu dans vos favoris. Quand un joueur attend sur une
carte, le chat propose de le rejoindre. En soirée, tout le monde va sur la même carte,
tirée au sort.

### Jouer en groupe

Tapez `/party`, ou faites un clic droit avec l'objet « Jouer en groupe » dans le hub :
le chat montre votre groupe et les joueurs à inviter d'un clic. L'invité a 60 secondes
pour accepter. Il n'y a pas besoin d'être opérateur, ni d'ouvrir MineControl.

Quand le chef entre dans un jeu, les membres présents au hub le suivent, dans la même
salle. Aux jeux de PvP, ils sont dans la même équipe si elle est assez grande. Un membre
encore dans une autre partie reçoit un lien pour les rejoindre.

| Commande | Effet |
|---|---|
| `/party Pseudo` | inviter un joueur |
| `/party quitter` | sortir du groupe |
| `/party exclure Pseudo` | sortir quelqu'un du groupe (chef) |
| `/party chef Pseudo` | donner sa place de chef |
| `/party dissoudre` | défaire le groupe (chef) |

`/groupe` et `/p` font la même chose. Un joueur déconnecté garde sa place cinq minutes.
Si le chef est absent plus de 30 secondes, un autre membre le remplace.

### Le profil et les succès

Dans le hub, l'objet **Ton profil** ou la commande `/profil` montre vos parties, vos victoires et vos
records. Le résumé montre aussi le titre que vous portez et le jeu auquel vous jouez le plus. Il mène à une page par catégorie, et à **Tous**
pour voir chaque jeu d'un coup. Deux autres pages s'en ouvrent :

- **Succès** : 28 défis, comme « gagner un Murder en étant le tueur » ou « finir un Jump sans tomber ».
  Ils se voient tous d'un coup ; à gauche, trois boutons gardent tous les succès, les débloqués ou ceux qui manquent. Un clic ouvre
  la page qui les nomme, avec votre progression quand elle se compte. Chacun donne un titre : sur cette page, cliquez sur un succès
  débloqué pour le porter. Dans la vue d'ensemble, c'est Maj + clic gauche. Un cadenas ferme les autres.
  La touche L de Minecraft les montre aussi.
- **Récompenses** : choisissez une traînée et un effet de victoire parmi ceux que vous avez débloqués.

Le titre s'affiche sous le pseudo et la traînée suit vos pas, au hub seulement. Pendant que des joueurs se battent, les
titres disparaissent partout pour ne pas gêner la vue. L'effet de victoire salue les gagnants à la
fin d'une partie. Rien de tout cela n'aide à gagner.

Une partie compte dès qu'elle se joue à plusieurs et que vous la finissez, même si MineControl est fermé. En solo, seules
une course terminée et une sortie dans un jeu d'horreur comptent. Les manches jouées avant cette mise à jour sont reprises du classement de MineControl.

### Les titres : fondateur et admins

Dans l'onglet **Soirée**, la carte **Titres** met un titre devant un pseudo : « ♛ FONDATEUR »
pour une personne, « ✿ ADMIN » pour dix au plus. Tapez les pseudos ou choisissez-les dans la
liste proposée, puis cliquez sur **Enregistrer**. Le titre apparaît aussitôt dans le chat, au-dessus de la tête et en
haut de la liste des joueurs.

Il reste visible au hub, en regardant une partie, et dans les jeux d'élimination, les parcours, Gun Game, Pictionary et Téléphone dessiné. Les
autres jeux le cachent, pour ne trahir personne et laisser la couleur des équipes. Le titre
d'admin ne donne aucun droit. Celui de fondateur ouvre le menu décrit ci-dessous.

### Le menu du fondateur

Le fondateur mène la soirée sans quitter Minecraft. Au hub et dans les salles d'attente, il a
un objet que les autres n'ont pas : « Menu du fondateur », une étoile à ouvrir d'un clic droit. La commande
`/fondateur` ouvre le même menu.

Il a aussi trois récompenses à lui, dans **Ton profil**, puis **Récompenses**, à côté de la couronne :

- **Shogun de Hanami**, un titre en lettres d'or qui brillent ;
- **Ailes du phénix**, une traînée : de grandes ailes de feu, qui battent quand vous courez ou volez (F5 pour voir les vôtres) ;
- **Le couronnement**, un effet de victoire : deux dragons s'enroulent autour de vous et une couronne géante descend du ciel.

Un clic les met, un autre les enlève. Les autres joueurs ne voient pas ces trois cases.

| Bouton | Effet |
|---|---|
| **Envoyer** | tout le monde dans le jeu choisi, sauf si une partie est en cours |
| **Rappeler** | tout le monde au hub ; le menu demande confirmation si une partie est en cours |
| **Lancer** | la partie commence tout de suite, pendant son compte à rebours |
| **Arrêter** | une seule partie, choisie dans la liste ; elle ne rapporte aucun point |
| **Annonce** | votre texte en grand chez tous les joueurs, et dans le chat |
| **Joueurs** | un clic sur un joueur ouvre sa fenêtre : aller le voir, ou l'expulser après une confirmation |

- **Lancer** demande d'être opérateur (onglet **Joueurs**). Depuis le hub, il choisit la salle
  la plus remplie et vous y emmène comme spectateur.
- Pour une annonce, tapez `/annonce` puis votre texte, sans guillemets. Au-delà de 40 lettres, l'écran
  invite à le lire dans le chat.
- Vous ne pouvez pas rejoindre un joueur pendant que vous jouez. Sinon, vous regardez sa partie : en volant à côté
  de lui, ou depuis le balcon dans les jeux qui en ont un.
- Un joueur expulsé est déconnecté, mais peut revenir. Pour l'en empêcher, utilisez la liste blanche.
- Le menu ne s'ouvre pas quand vous volez en spectateur : tapez `/hub` d'abord.

Le menu suit le pseudo du fondateur. Gardez la vérification des comptes Minecraft activée (`online-mode`),
sinon quelqu'un d'autre pourrait prendre ce pseudo.

### PvP : BedWars, Rush, Shiro, Hikabrain, The Towers, Gun Game, Bataille de peinture et Vol de bannière

Un clic sur l'un de ces jeux demande d'abord la taille des équipes, sauf au Gun Game, où chacun joue pour soi :

| Jeu | Tailles | Parties en même temps |
|---|---|---|
| BedWars | 1v1v1v1, 2v2v2v2, 3v3v3v3 ou 4v4v4v4 | 2 |
| Rush | 1v1, 2v2, 3v3 ou 4v4 | 3 |
| Shiro | 1v1, 2v2, 3v3 ou 4v4 | 3 |
| Hikabrain | 1v1, 2v2 ou 3v3 | 5 |
| The Towers | 1v1, 2v2, 3v3 ou 4v4 | 3 |
| Bataille de peinture | 1v1, 2v2, 3v3 ou 4v4 | 3 |
| Vol de bannière | 1v1, 2v2, 3v3 ou 4v4 | 3 |

Le serveur vous envoie dans une salle qui attend des joueurs pour cette taille, ou en
ouvre une nouvelle. Le chat prévient alors les autres, qui cliquent sur « [Rejoindre] ».
Le bouton « Regarder » mène à la partie la plus remplie.

Dans la salle d'attente, faites un clic droit avec l'objet « Choisir mon équipe » pour
rejoindre une couleur. Le hasard complète les équipes. Deux équipes suffisent pour
commencer, même au BedWars.

Si vous êtes seul, ou tous dans la même équipe, c'est un entraînement contre la montre.
Le serveur garde vos meilleurs temps, seul et en coop. Quand un autre joueur arrive,
vous avez 10 secondes pour choisir vos équipes.

L'épée frappe sans temps de recharge et repousse aussi fort qu'en 1.8 : un joueur touché
en l'air est soulevé, et un clic qui passe juste à côté du corps compte. Une victime ne
prend qu'un coup par demi-seconde, comme en 1.8. Le reste du combat est celui de
Minecraft aujourd'hui, avec trois habitudes de la 1.8 en plus :

- **parez** avec un clic droit, épée en main : la moitié du coup est arrêtée ;
- **sautez** en frappant, même en courant, pour un coup critique ;
- **posez** vos blocs aussi vite que vous cliquez, le serveur n'en perd plus.

Comme en 1.8, il n'y a pas de main gauche : prenez vos blocs en main pour les poser. Un objet
envoyé dans la main gauche revient aussitôt dans l'inventaire.

Vous cassez les blocs posés par les
joueurs et les lits adverses, jamais la carte. Gardez un objet en main pour casser
un bloc : la main vide ne casse rien. À BedWars, à Rush et à Shiro, un clic droit sur
un marchand de votre base ouvre sa boutique.

Rien ne se construit autour des lits, des départs, des marchands et des forges, ni trop
haut : un bloc posé là disparaît aussitôt et revient dans votre inventaire.

**BedWars**, dans l'Archipel, oppose jusqu'à quatre équipes. Chacune a une île et un
lit. Tant que votre lit tient, vous revenez après 5 secondes. Sans lui, la prochaine
mort est la dernière. Le fer et l'or tombent à votre forge, sur autant de tas que le mode a de joueurs
par équipe : un en 1v1, quatre en 4v4. Toutes les bases donnent autant, même celle d'un joueur seul. Une pierre dorée
marque chaque emplacement. Les diamants tombent sur les
îlots, les émeraudes sous le grand cerisier. Contre des diamants, le forgeron améliore
toute l'équipe et pose des pièges sur votre île. Les lits disparaissent après
18 minutes et la partie finit au plus tard 5 minutes après. Défi : cassez les trois
autres lits.

**Rush**, sur les Rivages, oppose deux équipes. Seule la TNT détruit un lit : posez-la,
puis allumez-la au briquet. Elle allume aussi ses voisines, et votre propre lit ne risque
rien. Le bronze, le fer et l'or tombent à votre forge, sur autant de tas que le mode a de joueurs par équipe,
comme à BedWars. L'or tombe plus vite sous le grand torii,
et les diamants sur deux îlots dès 3 minutes. Quatre marchands vous attendent : bâtisseur,
artificier (TNT et briquet), tavernier et armurier. Vous revenez après 5 secondes tant que
votre lit tient, mais une mort vous prend tout ce que vous avez acheté. Les lits
disparaissent après 20 minutes et la partie finit au plus tard 10 minutes après. Défi :
faites sauter le lit d'en face.

**Shiro** se joue entre deux châteaux. Montez en haut du donjon adverse et plongez dans
son bassin : la première équipe à 10 plongeons gagne. Une mort ne coûte que votre
équipement. La forge de chaque château a autant de tas que le mode a de joueurs par équipe.
Après 20 minutes, l'équipe en tête gagne ; à égalité, le prochain plongeon
décide. Défi : trois plongeons.

**The Towers** se joue au-dessus du vide, entre deux bases et trois pagodes. Rien ne les
relie : construisez vos ponts pour rejoindre le milieu, puis la base d'en face. Sautez dans le
bassin au fond de la base d'en face : chaque plongeon vaut un point, il en faut 10. Un
bassin se ferme 5 secondes après un point. Il n'y a pas de marchand : prenez ce qu'il faut
dans les coffres de votre réserve, remplis toutes les 3 minutes, puis fabriquez épées,
pioches et armures sur l'établi et enchantez-les à l'étude. Les pagodes du milieu donnent
le fer et le lapis sur les côtés, l'expérience, l'or et les diamants au centre. Coffres et pagodes
donnent le double dès 3 joueurs par équipe, et le triple dès 5. Une mort
vous prend tout, sauf une tenue en cuir et 32 blocs de verre. Après 25 minutes, l'équipe
en tête gagne ; à égalité, le prochain plongeon décide. Défi : trois plongeons.

**Hikabrain** se joue sur un mur de grès plein, large d'un seul bloc, entre deux lits.
Il descend jusqu'au vide : on ne passe pas dessous, mais on peut le creuser. Touchez le lit d'en
face pour marquer un point. Tout le monde repart alors de son camp et le mur
est refait. La première équipe à 5 points gagne. Après 12 minutes, l'équipe en tête
gagne ; à égalité, le prochain point décide. Défi : touchez le lit d'en face.

**Gun Game** se joue chacun pour soi, dans un quartier de forgerons sur deux niveaux. Tout le monde commence avec un fusil à
mèche. Chaque adversaire éliminé vous donne l'arme suivante, et il y en a dix. Quatre se jouent au corps à corps :
si l'une d'elles vous bat, vous perdez une arme. La dernière est un simple éventail, et la première victoire
avec lui gagne la partie. Vous revenez toujours loin des autres. Défi : un mannequin de paille par arme.

**Bataille de peinture** oppose deux équipes sur une feuille géante, posée sur le bureau d'un calligraphe. Un clic droit peint avec le
pinceau, qui a 40 tirs, et le seau fait une grande tache toutes les 8 secondes. Sur votre couleur, vous courez plus
vite et le pinceau se remplit ; sur l'autre, vous traînez. Les tirs blessent aussi. Après trois
minutes, l'équipe qui a peint le plus de papier gagne. Défi : peignez la moitié de la feuille.

**Vol de bannière** se joue entre un fort en automne et un fort sous la neige. Volez la bannière d'en face et rapportez-la sur votre
terrasse. Pour marquer, la vôtre doit être chez vous. Trois chemins et un souterrain relient les deux
forts. Le voleur brille à travers les murs et court un peu moins vite. S'il tombe, touchez votre bannière au sol pour la renvoyer au
fort ; sinon, elle rentre seule après 15 secondes. La première équipe à trois bannières gagne. Après 12 minutes, l'équipe
en tête gagne ; à égalité, la prochaine bannière décide. Défi : volez la bannière et rapportez-la.

Un joueur en retard rejoint l'équipe la moins nombreuse. À BedWars et à Rush, c'est
une équipe qui a encore son lit ; pendant les 3 premières minutes de BedWars, il
reçoit plutôt une île libre. Un joueur éliminé vole autour de la carte pour suivre la
fin.

### Élimination : TNT Run, Spleef, Dé à coudre et Block Party

À **TNT Run**, le sol disparaît sous vos pas : courez sans vous arrêter, le dernier
debout gagne.

À **Spleef**, le clic gauche casse la neige avec la pelle. Le clic droit lance une
boule de neige, aussi vite que vous cliquez : elle casse le bloc touché, même loin. S'enfermer
dans un coin ne protège donc pas.

Dans ces deux jeux, un joueur éliminé devient spectateur : il vole où il veut autour
de l'arène pour suivre la partie. Pour rentrer au hub avant la fin, il maintient
pendant une seconde les touches pour s'accroupir et pour sauter, que l'écran lui
rappelle.

Au **Dé à coudre**, chacun saute à son tour d'un grand plongeoir dans une source
chaude. Vous avez 12 secondes pour sauter. Là où vous tombez, un bloc à votre couleur
remplace l'eau : il reste de moins en moins de place. Vous n'avez qu'une chance : si
vous ratez l'eau ou attendez trop longtemps, vous êtes éliminé. Sauter dans un trou
d'un seul bloc, c'est un « dé à coudre » : il rapporte une vie, qui rattrape un saut
raté. Quand le bassin est plein, il se remplit de nouveau, en plus petit. Le dernier
en vie gagne. Si vous êtes seul, c'est un entraînement : la partie commence dès qu'un
ami arrive.

À la **Block Party**, dansez sur la piste du festival tant que la musique joue. Quand elle s'arrête, une couleur s'affiche : elle remplit
aussi les écrans et votre barre d'objets. Courez dessus, car le reste du sol disparaît. Chaque manche laisse moins de temps, sur un nouveau
dessin. À partir de la cinquième, certaines manches ont un piège : le mot n'a pas sa propre couleur, la couleur affichée est
celle qui disparaît, ou tout va plus vite. Le dernier debout gagne. Si les derniers tombent ensemble, ils rejouent la
manche, deux fois au plus, puis ils sont ex æquo. Seul, c'est un entraînement qui garde votre meilleur nombre de manches.

### Parcours : Jump, Course de bateaux, Dropper et Course en élytres

Le **Jump** est une course jusqu'au sommet. Chaque parcours a six étapes, marquées par
un torii : une chute ramène à la dernière étape atteinte. Ascension fait le tour de la
montagne jusqu'à la pagode, en 8 minutes au plus. Falaise grimpe une paroi gelée, et
Squelette les os d'un géant sous la lune rouge, en 10 minutes au plus.

Le **Dropper** est une course vers le bas. Chacune de ses six cartes a six puits, de plus
en plus difficiles.
Les passages sont étroits : attendez-vous à recommencer. Laissez-vous tomber, évitez
les obstacles et finissez dans l'eau : elle mène au puits suivant. Si vous touchez
autre chose, l'écran affiche « Raté ! » et vous recommencez le même puits. Une course
dure au plus 15 minutes.

La **Course de bateaux** se joue sur la glace, en trois tours. Chacun a son bateau, que rien ne casse. La glace bleu foncé va plus vite.
Une chute, ou un bateau quitté avec la touche pour s'accroupir, vous ramène à la dernière porte. L'écran indique le tour et votre
place. Une course dure au plus 10 minutes. Vous avez le choix entre six pistes :

- **Jardin de glace** : un pont sans bordure sur un lac, un tunnel de torii, un temple et une forêt de bambous, la nuit ;
- **Mont Fuji** : une journée de neige, un lac gelé, une grotte sous la montagne et un château de glace ;
- **Nuit des lanternes** : une ville en fête, ses échoppes, ses ponts et son feu d'artifice ;
- **Cratère de l'oni** : la lave au bord de la glace, et un démon dont vous traversez la bouche ;
- **Palais sous la mer** : des coraux, un abîme et les côtes d'une baleine, jusqu'au palais du roi dragon ;
- **Voie lactée** : une route arc-en-ciel entre les étoiles, sans bordure en ligne droite.

La **Course en élytres** se joue en volant, en deux tours. Élancez-vous de la terrasse, puis appuyez encore sur la touche de saut pour ouvrir vos
ailes. Passez chaque anneau dans l'ordre : des étincelles entourent le prochain. Un anneau doré vous propulse là où vous regardez, un anneau bleu vous
fait remonter. Si vous manquez un anneau, vous posez ou tombez à l'eau, vous repartez du dernier passé. S'accroupir fait la même chose :
restez accroupi pour attendre, relâchez pour repartir. Une course dure au plus 10 minutes. Vous avez le choix entre six cartes :

- **Vallée** : une gorge, un village sur l'eau et des cerisiers au soleil couchant ;
- **Mer du dragon** : une vague géante, des bateaux fantômes, puis la remontée d'un volcan ;
- **Gorge des érables** : un canyon d'automne, ses cascades, ses ponts et un renard à neuf queues ;
- **Néo-Edo** : une ville de néons, la nuit, entre ses tours, ses voitures volantes et ses carpes de lumière ;
- **Jardin du géant** : un jardin où tout est immense, un bonsaï à remonter en spirale et un chat qui dort ;
- **Royaume de Yomi** : les enfers japonais, un lac de sang, une lanterne qui rit et les côtes d'un squelette géant.

Dans ces quatre jeux, dès que 30 % des joueurs sont arrivés, les autres ont une minute
pour finir, sinon c'est perdu. Le serveur garde le meilleur temps de chacun sur
chaque carte. Le record et le nom de qui le tient sont affichés au départ et dans la
fenêtre où l'on choisit sa carte. Quand un record tombe, tout le hub le sait.

### Mystère : Hide and Seek, Murder, Loup-garou, Hanako, Kamikakushi et L'imposteur

À **Hide and Seek**, les joueurs se cachent en se changeant en objet du décor : un
village de nuit, un port au couchant, ou un village maudit, plus sombre. Un chercheur est tiré au sort pour environ cinq joueurs :

- **Cachés** : vous avez 30 secondes pour choisir un objet et vous placer. Après
  une seconde sans bouger, vous devenez un vrai bloc. Bougez pour repartir. Avec
  la clochette, choisissez un des neuf sons pour narguer les chercheurs : ils
  l'entendent de partout sur la carte, et savent de quelle direction il vient.
- **Chercheurs** : vous avez 5 minutes. Avec la lanterne en main, faites un clic
  droit sur un objet pour savoir si c'est un joueur. Un joueur trouvé cherche
  avec vous.

Un joueur caché qui ne se sert pas de sa clochette miaule de temps en temps, plus
souvent pendant la dernière minute. Les cachés gagnent s'il en reste un à la fin.
Un joueur qui arrive en cours de partie cherche avec les autres. Seul, vous
pouvez visiter la carte et essayer les déguisements et les sons : la partie
commence dès qu'un ami vous rejoint.

À **Murder**, un tueur se cache parmi vous dans une auberge japonaise, la nuit.
Chacun ne voit que son propre rôle, et les armes arrivent après 10 secondes :

- **Tueur** : éliminez tout le monde sans vous faire voir. Avec le couteau, un clic
  gauche frappe de près et un clic droit le lance (une fois toutes les 6 secondes).
- **Détective** : trouvez le tueur. Un clic droit tire tout de suite, sans charger
  l'arc, puis il faut attendre 5 secondes. S'il meurt, son arc reste au sol : un
  innocent peut le reprendre.
- **Innocents** : survivez et ramassez les lingots. Dix lingots donnent un arc avec
  une seule flèche.

Tout coup tue. Qui abat un innocent par erreur meurt aussi. Le tueur gagne s'il ne
reste personne ; les autres gagnent s'il meurt, s'il part ou si les 5 minutes
passent. Pendant la dernière minute, tout le monde brille à travers les murs.
Certaines bibliothèques se traversent et certains placards cachent une échelle.

Un joueur éliminé ou arrivé en retard vole dans l'auberge pour suivre la partie. À
moins de 4 joueurs, c'est une visite libre : essayez les armes et cherchez les
passages, la partie commence dès que vous êtes 4.

Au **Loup-garou**, des loups se cachent parmi les habitants d'un hameau japonais.
Chacun reçoit une carte secrète :

- **Loups-garous** (un pour quatre joueurs) : chaque nuit, ils choisissent ensemble
  une victime. Ils se parlent avec `/loup` suivi du message, sans guillemets.
- **Voyante** : chaque nuit, elle découvre le rôle d'un joueur.
- **Sorcière** : elle a une potion pour sauver la victime et une pour tuer.
- **Chasseur** (dès 8 joueurs) : s'il meurt, il emporte quelqu'un avec lui.
- **Cupidon** (dès 10) : la première nuit, il lie deux amoureux. Si l'un meurt,
  l'autre aussi.
- **Petite fille** (dès 12) : la nuit, elle lit les messages des loups, sans les noms.
- **Villageois** : ils observent, débattent et votent.

La nuit, ceux qui dorment ont l'écran noir et les autres choisissent dans un menu
avec les têtes des joueurs. Un clic droit avec la cloche rouvre ce menu. Le jour,
les morts et leur rôle sont annoncés, puis vous avez 2 minutes pour débattre autour
du feu. Un clic droit indique que vous êtes prêt : à la majorité, le vote commence.
Pour voter, regardez un joueur et faites un clic droit, ou cliquez dans le vide pour
ouvrir la liste et le vote blanc. Une égalité n'élimine personne.

Le village gagne quand il n'y a plus de loups. Les loups gagnent dès qu'ils sont
aussi nombreux que les autres. Un loup et un villageois amoureux gagnent ensemble
s'ils restent seuls. À moins de 6 joueurs, le hameau se visite librement.

Sur Discord, coupez tous vos micros la nuit ; les morts les gardent coupés jusqu'à
la fin. N'écrivez pas non plus dans le chat ordinaire la nuit : le jeu ne peut pas
le bloquer.

**Hanako** est un jeu d'horreur, et tout le monde est dans la même équipe. Vous êtes
enfermés la nuit dans une vieille école japonaise avec le fantôme d'une écolière :

- **Le but** : trouvez les talismans cachés dans les salles et rapportez-les à l'autel du
  hall, deux au plus à la fois. Il en faut de 4 à 8 selon le nombre de joueurs. Une fois les premiers
  posés, une vieille aile s'ouvre : les derniers sont là. Leur place change à chaque partie.
- **La lampe** : un clic droit l'allume ou l'éteint. Elle éclaire quatre minutes ; des piles
  sont cachées dans les salles.
- **Hanako** entend courir de loin, marcher de près, et n'entend pas les joueurs accroupis. Elle vous voit mieux
  avec la lampe allumée. Un cœur qui bat annonce qu'elle approche. Pour lui échapper, sortez de sa vue ou
  cachez-vous dans un casier d'un clic droit, sans qu'elle vous voie y entrer. Accroupissez-vous pour en sortir.
- **Attrapé**, vous vous réveillez au cachot, au sous-sol. Un ami vous libère en restant
  quelques secondes devant la grille. La deuxième fois, vous regardez la fin en volant.
  Seul, la serrure finit par céder.
- **Les poupées** de la vieille aile n'avancent que si personne ne les regarde.
- **La fuite** : au dernier talisman, tenez 30 secondes, puis la porte du hall s'ouvre. Vous avez une
  minute pour traverser la cour jusqu'au torii.

Une partie dure 10 à 15 minutes. Le jeu se joue de 1 à 8 : à plus, on a moins peur. Si c'est complet, vous regardez la partie,
et vous passez en premier la fois suivante. Mettez un casque
et baissez la luminosité de Minecraft. Certains bruits et certaines ombres ne sont que pour vous.
Le jeu contient des cris et des visages qui surgissent en plein écran : prévenez les personnes sensibles
et ne le proposez pas aux plus jeunes.

**Kamikakushi** (« caché par les dieux ») est une aventure d'horreur qui se vit comme une histoire, tous dans la même
équipe. Le dernier train de nuit s'arrête au milieu des arbres, et tout le monde a disparu sauf vous. L'histoire
a six chapitres et deux fins. Les indices, les papiers trouvés et les objectifs s'affichent au milieu de l'écran, et le **carnet**,
à côté de la lampe, les garde tous :

- **L'arrêt** : fouillez les valises pour trouver trois billets, qui donnent le code de la cabine. Trouvez ensuite un fusible
  dans chacun des trois wagons et branchez-les dans le bon ordre pour rallumer les phares. Un contrôleur fait des rondes, toujours annoncées : cachez-vous accroupis entre deux
  banquettes, lampe éteinte, et ne bougez plus.
- **La forêt** : suivez le chemin. Il change dans votre dos. Quatre gardiens de pierre et quatre cloches en gardent la sortie.
  Au bout, des poupées pleurent, de 4 à 8 selon le nombre de joueurs : rendez chacune à la pierre de son disparu.
- **Le terrier** : sous la clairière, suivez le fil rouge, coupez ses bobines, puis serrez les deux cœurs en même temps pour rouvrir la
  sortie. Ce qui rampe là n'a
  pas d'yeux mais entend tout : courir s'entend de loin, marcher de près, avancer accroupi ne s'entend pas.
- **Le village** : les tables sont mises et il n'y a personne. Comparez les portraits et les bols, puis écoutez les téléphones.
  Quand la cloche sonne, entrez dans une maison et éteignez votre lampe.
- **La maison du médecin** : séparez-vous en deux groupes, un par aile. Ce qu'une aile montre s'explique dans l'autre. Ne
  regardez pas la patiente.
- **L'arbre** : rallumez les lanternes des disparus, du premier au dernier. Ici, le noir est dangereux : votre lampe s'épuise et se
  recharge près d'une lanterne allumée.
- **La fuite** : courez jusqu'au train. La fin dépend d'un choix fait juste avant.
- **Les énigmes** changent de solution à chaque partie. Parlez-vous : certains indices ne sont donnés qu'à un seul joueur, et
  la réponse est souvent loin de la question. Si vous restez bloqués, la forêt murmure un indice au bout de deux minutes,
  puis un meilleur, puis la réponse.
- **Le souffle** : on court cinq secondes, puis il faut le reprendre. La barre d'expérience montre ce qu'il en reste. Poursuivi,
  vous courez sans limite.
- **Pour avancer**, lisez ce que vous trouvez : le carnet du conducteur et la gravure de l'autel expliquent les
  règles de la forêt. Sept indices racontent ce qui s'est passé, et les
  derniers servent à la fin.
- **La lampe** s'allume et s'éteint d'un clic droit. Elle ne s'use que sous l'arbre, mais elle n'est pas toujours votre amie.
- **Attrapé** dans la forêt, vous vous retrouvez dans l'arbre mort, au nord-est de la clairière, ou dans une niche au sud
  du terrier. Un ami vous libère en restant devant les racines. Si tout le monde est pris, le passage recommence et les poupées rapportées restent acquises. C'est pareil au
  village et sous l'arbre. Chez le médecin et pendant la fuite, vous repartez simplement un peu plus loin.

Comptez au moins 20 minutes pour toute l'histoire quand on connaît toutes les réponses, et bien plus la première fois. Un
ami peut vous rejoindre en cours de route.
Le jeu est pensé pour 1 à 6 joueurs et en accepte 8, comme Hanako. Mettez un casque et la luminosité au plus
bas. Un joueur en retard rejoint un ami en cours de route. Le jeu ment : certains bruits, certaines silhouettes et même
**certains messages du chat signés d'un ami** sont inventés par la forêt et ne s'affichent que chez vous. Comme Hanako, il contient
des cris et des visages en plein écran, et il en contient bien plus : baissez le son avant de lancer la partie.

**L'imposteur** se joue de 4 à 12 joueurs sur le Dragon volant, un navire japonais de quinze salles qui vole au-dessus des nuages.
Avant la partie, le porte-kimonos de la salle d'attente vous laisse choisir votre couleur.

- **Innocents** : chacun a cinq tâches, écrites à droite de l'écran avec leur salle. Il y en a seize en tout : brancher des cordons,
  tenir la barre, abattre des lanternes, suivre une recette... Certaines se font en plusieurs endroits. Votre carte, dans la main,
  montre où aller. Quand toutes les tâches de tous les innocents sont faites, ils gagnent.
- **Imposteur** (deux à partir de 8 joueurs) : il a aussi une liste, mais il fait semblant, et rien n'est compté. Un clic gauche
  avec sa lame élimine un joueur tout proche, toutes les 25 secondes. Les autres ne voient ni sa lame ni son masque.
- **Sabotages** : avec son masque, l'imposteur éteint les lanternes, brouille les messages, ferme les portes d'une salle, ou lance une
  alerte de 45 secondes : deux mains de pierre à toucher ensemble au Cœur du dragon, ou un code à taper à deux endroits. Si
  personne ne sauve le navire à temps, l'imposteur gagne.
- **Passages** : les paravents dorés mènent l'imposteur sous le pont, d'où il ressort dans une autre salle. Pour les autres, ce sont
  de simples paravents.
- **Pour enquêter** : les miroirs montrent quatre endroits du navire, mais votre corps reste devant et peut être frappé. La Salle
  du plan compte qui se trouve dans chaque salle, et une étagère de la Source chaude dit qui est encore en vie. L'examen des
  talismans prouve devant tout le monde qu'un joueur est innocent.
- **Réunion** : cliquez sur un corps, ou sonnez la cloche du Grand banquet, une seule fois par partie. Vous parlez 75 secondes, puis vous
  votez : regardez un joueur et faites un clic droit, ou cliquez dans le vide pour ouvrir la liste et le vote blanc. Les votes sont
  montrés à la fin. En cas d'égalité, personne ne sort ; sinon, le joueur exilé quitte le navire par la planche, et on apprend s'il
  était l'imposteur.
- **Éliminé**, vous finissez vos tâches sans être vu, et elles comptent toujours. Ensuite, vous volez pour suivre la partie.

L'imposteur gagne quand il ne reste plus assez d'innocents, ou après 15 minutes sans compter les réunions. Sur Discord, coupez vos
micros en dehors des réunions, et les éliminés les gardent coupés. À moins de 4 joueurs, le navire se visite librement : essayez
toutes les tâches et les passages.

### Création : Build Battle, Pictionary et Téléphone dessiné

À **Build Battle**, tout le monde construit le même thème, tiré au sort, puis note
les autres. Chacun construit caché dans sa propre salle, et on découvre tout à la fin :

- **Construction** (5 minutes) : vous êtes en mode créatif, avec tous les blocs.
  Un double saut fait voler. Des murs peints cachent les salles des autres : la
  surprise est pour la fin.
- **Visite** (15 secondes par construction) : tout le monde est emmené de salle en
  salle. Volez autour, choisissez une note dans votre barre, de « Nul » à
  « Superbe », puis faites un clic droit. Vous pouvez changer d'avis jusqu'à la fin
  du temps. Sans note de votre part, c'est « Bien » qui compte. Personne ne note sa
  propre construction, et le nom du constructeur n'apparaît qu'après le vote.
- **Podium** : la meilleure moyenne gagne. Les ex æquo partagent leur place.

Seuls les animaux calmes sont permis, et la TNT n'explose pas. Les murs se
réparent tout seuls. Un joueur arrivé en retard regarde la partie en volant. À
moins de 3 joueurs, c'est un atelier libre : la partie commence dès que vous êtes 3,
dans des salles neuves.

Au **Pictionary**, chacun dessine à son tour sur la toile d'un grand théâtre, et les autres devinent :

- **Dessiner** : choisissez un mot parmi trois. Le plus difficile rapporte le plus. Gardez le clic droit enfoncé : le trait suit
  votre regard. Visez un pot pour changer de couleur. Votre barre contient trois pinceaux, un seau, une gomme, un retour en arrière
  et une page blanche.
- **Répondre** : tapez `/d` puis votre réponse, sans guillemets. Les accents et les majuscules ne comptent pas. Si vous êtes proche, le jeu
  affiche « Tu chauffes ! ».
- **Indices** : des lettres apparaissent à 60 et à 30 secondes de la fin. Plus vous trouvez tôt, plus vous gagnez de points.

Tout le monde dessine le même nombre de fois. On peut y jouer à deux, mais c'est plus drôle à trois ou plus. Seul, la toile est libre.

Au **Téléphone dessiné**, de 3 à 8 joueurs, chacun écrit une phrase dans un livre ou avec `/d`. Le joueur suivant la dessine, le suivant
décrit le dessin sans avoir lu la phrase, et ainsi de suite. Chacun est seul dans son atelier et ne voit que l'étape d'avant. Quand tout le
monde a cliqué sur « J'ai fini », on passe à la suite. À la fin, le théâtre raconte chaque histoire, étape par étape, et vous
donnez un coup de cœur aux meilleures. L'auteur qui en a le plus gagne. Les phrases et les dessins sont ensuite effacés du serveur.

### Mener une soirée

Démarrez le serveur depuis MineControl et ouvrez l'onglet **Soirée** :

- **Envoyer**, à côté de chaque jeu, l'annonce à l'écran puis y emmène tous les
  joueurs, même ceux qui attendaient ou regardaient ailleurs. Les boutons sont
  bloqués pendant une manche. Aux jeux de PvP, les joueurs sont répartis dans
  plusieurs salles : à 20 à Hikabrain, ce sont cinq parties en 2v2.
- **Rappeler tout le monde au hub** arrête la manche en cours après
  confirmation. Elle ne compte pas dans les scores.
- **Classement** : 3 points pour une victoire, 2 pour le
  deuxième, 1 pour le troisième, rien pour le dernier. Si le temps est écoulé,
  chaque joueur encore en jeu gagne 1 point. Au Jump, au Dropper et aux courses de bateaux et d'élytres, ceux qui ne sont pas
  arrivés n'ont pas de point. À Hide and Seek, chaque joueur jamais trouvé gagne
  3 points ; si tous sont trouvés, ce sont les chercheurs du départ. À Murder, chaque
  innocent en vie gagne 3 points si le tueur perd ; si le tueur gagne, il est
  premier, suivi du dernier éliminé. Au Loup-garou, tout le camp gagnant a 3 points,
  même ses morts. À Hanako, chaque joueur sorti de l'école a 3 points, et personne n'en a si aucun ne sort. À Kamikakushi, toute l'équipe a 3 points quand elle arrive au bout de l'histoire. À L'imposteur, tout le camp gagnant a 3 points, même ses éliminés. À Build Battle, les moyennes des notes font le podium, au Pictionary les points et au Téléphone dessiné les coups de cœur. Au Gun Game, l'arme atteinte donne la place. Aux autres jeux de
  PvP, toute l'équipe gagnante a 3 points ; à BedWars, les équipes suivantes comptent
  aussi, sauf la première éliminée. Les défis contre la montre ne comptent pas.
- **Afficher dans le chat** montre les cinq premiers aux joueurs.
- **Nouvelle soirée** remet le classement de la soirée à zéro. L'onglet **Général**, juste à côté, compte toutes les manches depuis la première
  et garde toujours ses points.
- **Records des parcours** donne le meilleur temps de chaque carte de Jump, de Dropper, de bateaux et d'élytres, et qui le tient.
- Les résultats peuvent aussi partir [dans un salon Discord](#écrire-dans-un-salon-discord).

Les joueurs lisent aussi le classement dans le jeu. Sur la place du hub, derrière
l'arrivée, un double panneau donne les dix premiers de la soirée et ceux du classement
général, qui compte toutes les manches depuis la création du serveur. Les trois meilleurs
de la soirée sont sur un podium avec leur propre apparence ; ceux du général ont leurs statues au
deuxième étage de la pagode. Tout change à la fin de chaque manche. « Nouvelle soirée »
vide la soirée, jamais le général.

Gardez MineControl ouvert pendant la soirée : il lit les résultats dans la
console et ne compte pas les manches jouées sans lui.

Si l'onglet propose une **mise à jour des mini-jeux**, arrêtez le serveur puis
cliquez sur « Mettre à jour ». Le monde et les scores sont gardés. Si la carte a
changé, le hub et les arènes sont redessinés au démarrage suivant. Les réglages
des plugins de mini-jeux reviennent à ceux de MineControl ; les anciens fichiers
restent dans le dossier `minigames-previous` du serveur. Si la mise à jour demande un
nouveau plugin, MineControl le télécharge : il faut alors une connexion Internet.

Vous pouvez cocher une sauvegarde du serveur juste avant. Si l'ordinateur s'éteint au
milieu, MineControl termine ou annule la mise à jour à son prochain lancement : le
serveur ne démarre jamais sur un mélange de deux versions. L'onglet Diagnostic garde
le journal, et permet de revenir à la version précédente.

## Icône et message d'accueil

À la création (étape Réglages) ou dans l'onglet Réglages, choisissez une
image : recadrez-la en carré, MineControl en fait l'icône 64 × 64 affichée
dans la liste Multijoueur de Minecraft et dans MineControl. Le message
d'accueil s'écrit sur deux lignes avec les codes `&` (boutons de couleurs et
de styles, « Centrer ») ; l'aperçu montre le résultat. Un serveur en marche
affiche sa nouvelle icône au prochain démarrage.

## Choisir, dupliquer ou importer un monde

Ouvrez **Mondes** dans la fiche du serveur. La première carte affiche le
dossier prévu au prochain démarrage. La date correspond à la dernière
modification du fichier `level.dat`. Les indications « Nether » et « End »
signalent les dimensions standard repérées sur le disque. Avant le premier
démarrage, le dossier prévu peut ne pas encore exister.

![Un monde sélectionné et deux autres cartes au choix dans MineControl](images/server-worlds.png)

Arrêtez le serveur avant toute modification. Pour essayer une carte sans
perdre votre progression, donnez-lui un nom de dossier libre.

- **Dupliquer** crée une copie locale du monde choisi avec les données des
  joueurs, les datapacks et les dimensions. Les fichiers de verrouillage et
  les identifiants de monde Paper sont exclus. Prévoyez la place pour une
  deuxième copie. Une copie dans le même serveur reste exposée à la suppression
  ou à la restauration de ce serveur. Gardez aussi une sauvegarde séparée.
- **Importer une carte** accepte un ZIP Java de confiance contenant un seul
  monde avec `level.dat`, à la racine ou dans un dossier. Vous pouvez utiliser
  l’export « carte seule » de MineControl. L’import conserve le niveau et les
  données de terrain des dimensions standard. Les mods, plugins, datapacks,
  statistiques et dossiers de joueurs du ZIP sont ignorés. Les cartes avec
  dossiers `_nether` et `_the_end` séparés demandent Paper.
  Le ZIP est limité à 4 Go et à 100 000 entrées. Les fichiers extraits
  peuvent occuper jusqu’à 16 Go en plus du ZIP pendant l’import.
- **Utiliser** puis **Utiliser ce monde** change le dossier du prochain
  démarrage après confirmation. L’ancien reste disponible dans la liste.
  Pour revenir dessus, arrêtez le serveur et choisissez-le de la même façon.

Avant de démarrer, vérifiez la compatibilité de la carte avec votre version
de Minecraft, vos mods et vos datapacks. Le contrôle du ZIP ne garantit pas
que le jeu saura l’ouvrir. Les réglages du serveur et les plugins restent
communs aux mondes. Dans Fallen Kingdom, vérifiez les bases et les règles
de la partie avant de la relancer.

Si la pré-génération est en cours ou en pause, terminez-la avant de
changer de monde. Le changement efface le suivi de la tâche terminée.
Vous pouvez ensuite activer la pré-génération sur la nouvelle carte.

## Partager la carte

Dans « Exporter », sélectionnez « Exporter la carte seule ». Le ZIP contient
les fichiers de niveau, régions, entités et points d’intérêt des dimensions
standard. Les dimensions personnalisées, les dossiers de joueurs, les plugins,
leurs réglages et l’historique des sauvegardes sont exclus. Des informations
comme la graine, les panneaux et le contenu des coffres restent dans le monde.
Vérifiez-les avant de partager le ZIP. Pour le reprendre sur un serveur
existant, utilisez **Mondes** puis **Importer une carte**. Le bouton
« Importer un serveur » attend un transfert privé complet.

## Changer de PC

Gardez ce transfert privé. Les configurations et les anciennes sauvegardes
peuvent contenir des mots de passe et des clés. Importez uniquement des
fichiers de confiance, car les plugins et les mods contiennent du code.

Sur l’ancien PC, choisissez « Exporter » puis « Exporter le serveur ».
MineControl fait une
sauvegarde fraîche (même serveur lancé) et prépare un fichier
`.minecontrol.zip` avec le monde, les réglages, toutes les sauvegardes et
l'historique des statistiques. Pour Fallen Kingdom, le transfert conserve
les équipes, les règles, les bases de la configuration courante et le lien
vers la sauvegarde d’avant-partie. Les autres plans restent sur le PC d’origine.
Utilisez une version compatible sur les deux PC.

Sur le nouveau PC, « Importer un serveur »
dans la liste des serveurs : le fichier est vérifié, le serveur recréé et
installé, puis son monde remis en place. Si le nom ou le port est déjà pris,
ou si le PC a moins de mémoire, MineControl l'ajuste et vous le dit.
Acceptez ensuite le CLUF Minecraft avant le premier démarrage.

## Donner les mods à ses amis

Dans l'onglet Mods d'un serveur Fabric, NeoForge ou Forge, « Partager avec
les joueurs » liste les mods dont les joueurs ont besoin (ceux qui ne servent
qu'au serveur sont retirés) et prépare au choix :

- un **pack pour launcher** (`.mrpack`), léger, à importer dans Modrinth App
  ou Prism Launcher : le bon loader et les mods s'installent seuls ;
- un **dossier de mods** (`.zip`) pour le launcher officiel, avec un
  `LISEZMOI.txt` qui dit quel loader installer et où copier les mods.

Envoyez le fichier vous-même : au-delà de 10 Mo, Discord le refuse, passez par
un site d'envoi de gros fichiers (WeTransfer, Swisstransfer…).

