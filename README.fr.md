<div align="center">

<img src="frontend/src/assets/favicon.svg" alt="Logo de MineControl" width="96" height="96">

# MineControl

**Créez, lancez et surveillez vos serveurs Minecraft depuis une seule application claire, sur Windows.**

[![CI](https://github.com/Lenular91/MineControl/actions/workflows/ci.yml/badge.svg)](https://github.com/Lenular91/MineControl/actions/workflows/ci.yml)
[![Release](https://img.shields.io/badge/release-v1.0.0-d8427f)](https://github.com/Lenular91/MineControl/releases/latest)
[![Licence : MIT](https://img.shields.io/badge/licence-MIT-d8427f)](LICENSE)
![Windows 11](https://img.shields.io/badge/Windows-11-0078D4)

[English](README.md) · Français

<img src="docs/images/dashboard.png" alt="Tableau de bord de MineControl" width="900">

</div>

MineControl tourne sur votre PC et réunit en un seul endroit tout ce qu'il
faut pour héberger des serveurs Minecraft Java, pour vous et vos amis :
choisissez une version, cliquez sur « Créer », et MineControl télécharge le
serveur depuis sa source officielle, le vérifie, trouve le bon Java et le
démarre. Suivez-le ensuite en direct, gérez les joueurs, sauvegardez,
ajoutez des mods et partagez-le avec vos amis, sans ligne de commande ni
tutoriel de redirection de ports.

## Fonctionnalités

| Fonction | Ce qu'elle fait |
|---|---|
| **Tous les serveurs** | Vanilla, Paper, Fabric, NeoForge et Forge, pour toutes les versions de Minecraft qu'ils prennent en charge. Versions stables, snapshots et anciennes versions sont bien distinguées. |
| **Téléchargements vérifiés** | Sources officielles uniquement, empreintes publiées contrôlées. Le bon Java (Temurin) s'installe en un clic. |
| **Console en direct** | Sortie colorée, recherche, commandes avec historique. |
| **Surveillance** | Processeur, mémoire, joueurs, durée et TPS de chaque serveur, graphiques de la dernière heure, diagnostic des plantages. |
| **Joueurs** | Whitelist, opérateurs, bannissements, expulsions, et statistiques des joueurs avec records et classements. |
| **Mondes** | Import d’une carte Java au format ZIP, duplication locale et choix du monde au prochain démarrage. |
| **Sauvegardes** | Manuelles ou programmées, même serveur lancé ; restauration vérifiée. |
| **Plugins, mods, modpacks, datapacks** | Catalogues Modrinth et Hangar, modpacks Modrinth, mises à jour proposées, mods prêts à donner aux joueurs. |
| **Optimisé d'office** | Mods de performance et options Java réglées dès la création ; le monde est pré-généré quand personne ne joue. |
| **Fallen Kingdom** | Créez un serveur Fallen Kingdom et menez la partie en maître du jeu : carte à la taille du groupe, répartitions des équipes proposées, règles, bases posées d'un clic en jeu, état de la partie parfois estimé, rejouer sur la même carte. |
| **Mini-jeux** | Un serveur prêt à jouer pour vos soirées : un hub de style japonais, quatre jeux et un classement tenu par MineControl. |
| **Identité du serveur** | Votre icône et un message d'accueil en couleurs sur deux lignes, avec l'aperçu de la liste Multijoueur. |
| **Thèmes** | Hanami, des cerisiers éclairés par des lanternes la nuit, ou l'un des trois autres paysages, avec huit couleurs d'accent. |
| **Jouer avec des amis** | Activez la liste blanche avant d’ouvrir le port Internet par UPnP. Un accès sans liste blanche demande un accord explicite. |
| **Transfert et partage** | Le transfert privé inclut les sauvegardes et les réglages Fallen Kingdom. L’export de carte seule fournit un ZIP des dimensions standard. |
| **Fiabilité** | Relance après un plantage, redémarrage quotidien avec compte à rebours en jeu, démarrage avec MineControl. |
| **Accès à distance** | Gérez vos serveurs depuis votre téléphone par un réseau privé Tailscale, protégé par mot de passe et désactivé par défaut. |

<div align="center">
<img src="docs/images/server.png" alt="Page d'un serveur : console en direct et mesures" width="900">
</div>

## Installer

1. Téléchargez **`MineControl-Setup-<version>.exe`** depuis la
   [dernière release](https://github.com/Lenular91/MineControl/releases/latest).
2. Lancez-le. L'installateur n'est pas signé : si Windows affiche
   « Windows a protégé votre ordinateur », cliquez sur **Informations
   complémentaires**, puis **Exécuter quand même**.
3. MineControl s'ouvre dans sa propre fenêtre. La fermer le laisse tourner en
   arrière-plan, avec une icône près de l'horloge.

Vos serveurs, mondes et sauvegardes sont dans `%LOCALAPPDATA%\MineControl`.
Une mise à jour ne les touche pas, et la désinstallation les garde sauf si
vous demandez de les effacer.

## Votre premier serveur

**Serveurs → Nouveau serveur**, puis :

1. choisissez le logiciel et la version de Minecraft ;
2. réglez le nom, la mémoire, le port, les joueurs, le message et l'icône ;
3. lisez et acceptez le [CLUF de Minecraft](https://aka.ms/MinecraftEULA)
   (MineControl ne l'accepte jamais à votre place) ;
4. MineControl installe tout, le serveur est prêt à démarrer.

<div align="center">
<img src="docs/images/create-server.png" alt="Assistant de création d'un serveur" width="900">
</div>

<div align="center">
<img src="docs/images/identity.png" alt="Icône et message d'accueil en couleurs avec leur aperçu" width="900">
</div>

Le guide complet est dans [docs/GUIDE.md](docs/GUIDE.md).

## À votre goût

MineControl s'ouvre sur **Hanami**, le jardin japonais de son hub de mini-jeux.
Sur le tableau de bord, chaque serveur a sa lanterne en papier, allumée quand il
tourne.

Envie d'une autre ambiance ? **Paramètres** propose trois autres paysages, huit
couleurs d'accent, la taille de l'interface et le contenu du tableau de bord. Le
changement est immédiat et chaque appareil garde ses choix.

<div align="center">
<img src="docs/images/themes.png" alt="Paramètres avec les quatre thèmes et les couleurs d'accent" width="900">
</div>

## Soirée mini-jeux

Dans **Nouveau serveur**, l'onglet **Mini-jeux** installe le hub, les jeux et
leurs réglages. Vos amis se connectent et choisissent un portail :

- **TNT Run** : le sol disparaît sous vos pas, le dernier debout gagne ;
- **Spleef** : cassez la neige sous les autres sans tomber vous-même ;
- **Jump** : une course de sauts jusqu'à la pagode, seul ou à plusieurs ;
- **Hide and Seek** : changez-vous en objet du village et ne bougez plus.

Depuis l'onglet **Soirée** du serveur, vous envoyez tout le monde au jeu suivant
et suivez les scores.

<div align="center">
<img src="docs/images/minigames.png" alt="Création d'un serveur de mini-jeux avec les quatre jeux inclus" width="900">
</div>

## Sécurité

- MineControl n'écoute que sur `127.0.0.1` : l'interface d'administration
  n'est jamais accessible depuis Internet.
- L'accès à distance passe par votre propre réseau privé Tailscale, avec un
  mot de passe, et reste désactivé tant que vous ne l'activez pas.
- Le CLUF de Minecraft n'est jamais accepté par quelqu'un d'autre que vous.
- Les serveurs sont lancés directement, jamais par un interpréteur de
  commandes ; les fichiers restent dans les dossiers de MineControl.
- Les actions destructrices demandent une confirmation, et un serveur est
  toujours d'abord arrêté proprement.

## Depuis les sources

**Essayer la version 1.1.0 en préparation.** Avec les prérequis ci-dessous,
lancez `scripts\preview.cmd`. Ce profil utilise `%LOCALAPPDATA%\MineControl-preview`
et le port 8791. La version installée conserve ses données habituelles.

Par défaut, `start.cmd` et `scripts\app.cmd` utilisent aussi ce profil.
Ils refusent le dossier standard de la version installée, même si
`MINECONTROL_DATA_DIR` le désigne. Si vous avez personnalisé le dossier de
production, utilisez `scripts\preview.cmd` pour ignorer les variables héritées.
Conservez une copie des données avant toute mise à niveau. La version 1.0.0
ne peut pas rouvrir une base migrée en révision 0021.

Prérequis : Windows 11, [uv](https://docs.astral.sh/uv/)
(`winget install astral-sh.uv`) et Node.js 24 (`winget install OpenJS.NodeJS.LTS`).

```bat
start.cmd
```

MineControl s'ouvre sur http://127.0.0.1:8791. Pour fabriquer
l'installateur, ajoutez [Inno Setup](https://jrsoftware.org/isinfo.php) et
lancez `scripts\build-installer.cmd`. Les vérifications à lancer sont dans
[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

**Technologies :** React, TypeScript, Vite, Tailwind CSS, shadcn/ui et
Recharts pour l'interface ; Python, FastAPI, Pydantic, SQLAlchemy, SQLite et
psutil pour le backend.

## Documentation

- [Guide d'utilisation](docs/GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md) et [décisions (ADR)](docs/adr/README.md)
- [Développement](docs/DEVELOPMENT.md) et [feuille de route](docs/ROADMAP.md)
- [Spécifications](docs/SPECIFICATIONS.md)
- [Journal des versions](CHANGELOG.md) (en anglais)

## Licence

[MIT](LICENSE) © 2026 Lenular91.

MineControl n'est pas affilié à Mojang Studios ni à Microsoft. Minecraft est
une marque de Mojang Synergies AB.
