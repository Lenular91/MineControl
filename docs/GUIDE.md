# Guide d'utilisation

Ce guide décrit MineControl fonction par fonction. Pour une présentation,
voir le [README](../README.fr.md).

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

## Créer un serveur

« Serveurs » puis « Nouveau serveur » :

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

## Gérer un serveur

En haut de la page d'un serveur : démarrer, arrêter proprement,
redémarrer (l'arrêt forcé demande une confirmation), ses mesures en direct
(processeur, mémoire, joueurs, TPS mesuré à la demande) et, après un
plantage, ses causes probables. Puis ses onglets :

- **Console** : sortie en direct, recherche, commandes avec historique.
- **Joueurs** : whitelist, opérateurs, bannissements, expulsions.
- **Statistiques** : records, classement et fiche de chaque joueur.
- **Graphiques** : la dernière heure de processeur, mémoire et joueurs.
- **Sauvegardes** : manuelles ou programmées, téléchargement et
  restauration vérifiée.
- **Plugins** (Paper) ou **Mods** (Fabric, NeoForge, Forge), **Datapacks** :
  catalogues Modrinth et Hangar, installations vérifiées, mises à jour
  proposées.
- **Fichiers** : gestionnaire limité au dossier du serveur.
- **Réglages** : configuration, icône, message d'accueil, fiabilité (relance
  après un plantage, redémarrage quotidien, démarrage avec MineControl) et
  `server.properties`.

## Accès à distance

Pour utiliser MineControl depuis votre téléphone ou un autre PC, ouvrez la
page « Accès à distance » et suivez les 5 étapes :

1. choisissez un mot de passe ;
2. installez [Tailscale](https://tailscale.com/download/windows) sur ce PC
   et sur l'autre appareil ;
3. connectez-vous à Tailscale, avec le même compte sur les deux ;
4. cliquez sur « Activer l'accès à distance » ;
5. ouvrez l'adresse affichée sur l'autre appareil, puis entrez le mot de
   passe.

MineControl n'est jamais ouvert à tout Internet : seuls vos appareils
Tailscale y accèdent, en HTTPS, avec le mot de passe. L'accès est désactivé
par défaut, et ses réglages ne se changent que depuis ce PC. Le PC doit
rester allumé avec MineControl lancé.

## Jouer avec des amis

Pour inviter des amis par Internet, ouvrez la page du serveur et cochez
« Ouvert aux amis » dans la carte « Jouer avec des amis ». Au démarrage du
serveur, MineControl ouvre son port sur votre box (UPnP) et affiche
l'adresse à leur envoyer ; ils l'ajoutent dans Minecraft (Multijoueur, puis
Ajouter un serveur). Le port est refermé à l'arrêt du serveur.

- L'UPnP doit être activé dans l'interface de la box (souvent dans Réseau
  ou NAT).
- Une connexion sans adresse publique (connexion partagée, 4G/5G) ne permet
  pas à vos amis de vous rejoindre directement : la carte le signale.
- Le bouton « Autoriser dans le pare-feu Windows » ajoute la règle du
  serveur, après la confirmation de Windows.
- Activez la liste blanche (onglet Joueurs) pour que seuls vos amis entrent.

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

Dans « Nouveau serveur », choisissez la carte « Fallen Kingdom ». Choisissez
le combat : « Récent », « Récent, combat 1.8 » (sans temps de recharge, pour
tout le monde) ou « Ancien (1.8.8) ». Indiquez les joueurs prévus : la carte
en dépend (1 300 × 1 300 blocs pour 10 joueurs). MineControl installe Paper,
le plugin FallenKingdom et, si besoin, OldCombatMechanics.

Dans l'onglet « Fallen Kingdom » du serveur :

1. **Joueurs et équipes** : choisissez une répartition (« 5v5 »,
   « 2v2v2v2v2 »…), ajoutez les pseudos ou « Répartir au hasard », puis
   indiquez le maître du jeu (il ne joue dans aucune équipe). Le nombre de
   joueurs prévus se change à tout moment.
2. **Règles** : un modèle (Classique ou Rapide) ou vos valeurs, puis
   « Appliquer ».
3. Démarrez le serveur, connectez-vous en maître du jeu, puis **Préparer** :
   langue, bordure, équipes, joueurs et règles sont envoyés au plugin.
4. **Bases** : pour chaque équipe, « Aller à la base » vous téléporte à
   l'emplacement et vous envoie un lien dans le chat. Cliquez-le pour poser
   la base (ou tapez la commande affichée).
5. **Lancer** : MineControl sauvegarde le serveur (« Avant la partie »),
   puis la partie démarre. L'onglet montre l'état (en cours, en pause) et le
   jour, que le plugin enregistre toutes les 5 minutes.
   « Rejouer sur la même carte » remet cette sauvegarde, serveur arrêté.

## Icône et message d'accueil

À la création (étape Réglages) ou dans l'onglet Réglages, choisissez une
image : recadrez-la en carré, MineControl en fait l'icône 64 × 64 affichée
dans la liste Multijoueur de Minecraft et dans MineControl. Le message
d'accueil s'écrit sur deux lignes avec les codes `&` (boutons de couleurs et
de styles, « Centrer ») ; l'aperçu montre le résultat. Un serveur en marche
affiche sa nouvelle icône au prochain démarrage.

## Changer de PC

Sur l'ancien PC, ouvrez le serveur puis « Exporter » : MineControl fait une
sauvegarde fraîche (même serveur lancé) et prépare un fichier
`.minecontrol.zip` avec le monde, les réglages, toutes les sauvegardes et
l'historique des statistiques. Sur le nouveau PC, « Importer un serveur »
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

