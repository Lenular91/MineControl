# MineControl

Application web locale pour créer, lancer, administrer et surveiller des
serveurs Minecraft sur Windows 11, depuis une interface centralisée.

## Installer MineControl

Téléchargez `MineControl-Setup-<version>.exe` et lancez-le. L'installateur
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

## Fabriquer l'installateur

Prérequis : ceux du développement ci-dessous, et Inno Setup
(`winget install JRSoftware.InnoSetup`).

```bat
scripts\build-installer.cmd
```

Le résultat est `dist\MineControl-Setup-<version>.exe` (la version vient de
`backend/pyproject.toml`). `--skip-installer` s'arrête au dossier
`installer\build\MineControl`.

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

## Démarrer depuis les sources

Prérequis : [uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv`)
et Node.js 24 (`winget install OpenJS.NodeJS.LTS`).

```bat
start.cmd
```

MineControl s'ouvre sur http://127.0.0.1:8000. Il n'est accessible que depuis
cette machine. Les données sont stockées dans `%LOCALAPPDATA%\MineControl`.

## Technologies

- **Frontend** : React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Recharts.
- **Backend** : Python, FastAPI, Pydantic, SQLAlchemy, SQLite, psutil.

## Documentation

- [Spécifications](docs/SPECIFICATIONS.md)
- [Architecture](docs/ARCHITECTURE.md) et [décisions (ADR)](docs/adr/README.md)
- [Développement](docs/DEVELOPMENT.md) : installation, commandes, tests, conventions
- [Feuille de route](docs/ROADMAP.md)

## Statut

Phases 1 à 24 terminées : fondations, tableau de bord des ressources
de la machine, journal des événements, catalogue des versions Minecraft
(Vanilla, Paper, Fabric, NeoForge et Forge), gestion de Java (Temurin depuis Adoptium, vérifié, en un
clic) et **création et lancement des serveurs** : assistant de création,
téléchargement vérifié, EULA acceptée explicitement, démarrage, arrêt propre,
redémarrage, arrêt forcé confirmé, reprise des serveurs orphelins, et
**console en temps réel** : sortie en direct colorée, recherche, envoi de
commandes avec leur historique, et **monitoring** : processeur, mémoire,
joueurs connectés et durée de fonctionnement de chaque serveur, avec la
dernière heure en graphiques, et leurs totaux sur le tableau de bord, et
**gestion des joueurs** : whitelist, opérateurs, bannissements de joueurs et
d'adresses IP, expulsion, sur un serveur en marche, et **sauvegardes** :
manuelles ou automatiques, serveur arrêté ou en marche, téléchargement et
restauration vérifiée, et **configuration et fichiers** : réglages de
`server.properties` vérifiés, gestionnaire de fichiers du serveur (édition des
fichiers texte, envoi, renommage, suppression confirmée), et **plugins** des
serveurs Paper : catalogue Modrinth et Hangar par catégories, trié et sans
doublons, installation vérifiée par l'empreinte publiée, activation,
désactivation, filtres, mises à jour proposées, et
**diagnostic et performances** : causes probables d'un plantage, TPS mesuré
sur demande, options Java optimisées et recommandations de réglages
appliquées d'un clic, et **fiabilité en marche**, au choix pour chaque
serveur : relance après un plantage (3 fois en 10 min au plus), redémarrage
quotidien avec compte à rebours dans le chat, démarrage avec MineControl
(jamais sans EULA acceptée), et **serveurs Fabric et mods** : installation
vérifiée du loader, Fabric API proposée à la création, onglet Mods avec le
catalogue Modrinth (sans les mods réservés aux joueurs), dépendances
signalées et mises à jour proposées, et **modpacks Modrinth** : serveur créé
depuis le catalogue ou un fichier `.mrpack` (Fabric, NeoForge ou Forge, à la
version exacte du loader du pack), fichiers vérifiés,
mise à jour après une sauvegarde qui garde vos changements, et pack exact à
donner aux joueurs, et **serveurs NeoForge et Forge** : installateur officiel
vérifié puis exécuté avec un Java géré, builds stables (NeoForge) ou
recommandés (Forge, Minecraft 1.13 et plus) seulement, onglet Mods avec le
catalogue Modrinth du loader, et **serveur optimisé et monde pré-généré** :
mods de performance dès la création et monde généré à l'avance quand
personne ne joue. L'**interface** suit un design system commun : bloc
coloré par serveur, notifications quand un serveur est prêt ou s'arrête,
confirmations destructrices dans une boîte de dialogue, affichage adapté aux
téléphones, contrastes vérifiés par calcul et navigation au clavier.
MineControl s'**installe** comme un programme Windows et s'ouvre dans sa
propre fenêtre, avec une icône près de l'horloge, et s'utilise **à distance**
depuis un téléphone ou un autre PC par un réseau privé Tailscale.

Fermer MineControl arrête proprement les serveurs en marche.
