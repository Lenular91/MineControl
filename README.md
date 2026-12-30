<p id="top" align="center">
<a href="https://github.com/Lenular91/MineControl/releases/latest"><img src="docs/readme/fr/banner.svg" width="100%" alt="MineControl. Créez, lancez et surveillez vos serveurs Minecraft depuis une seule application, sur Windows."></a>
</p>

<p align="center">
<a href="https://github.com/Lenular91/MineControl/releases/latest"><img src="docs/readme/fr/button-download.svg" alt="Télécharger pour Windows"></a>
<a href="README.en.md"><img src="docs/readme/fr/button-language.svg" alt="Read in English"></a>
</p>

<p align="center">
<a href="https://github.com/Lenular91/MineControl/actions/workflows/ci.yml"><img src="https://github.com/Lenular91/MineControl/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<a href="https://github.com/Lenular91/MineControl/releases/latest"><img src="https://img.shields.io/badge/release-v1.0.0-d8427f" alt="Release v1.0.0"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-d8427f" alt="Licence : MIT"></a>
<a href="#installer"><img src="https://img.shields.io/badge/Windows-11-7f5789" alt="Windows 11"></a>
</p>

<p align="center">
<a href="#fonctionnalités">技&nbsp;Fonctionnalités</a> &ensp;
<a href="#installer">入&nbsp;Installer</a> &ensp;
<a href="#votre-premier-serveur">始&nbsp;Débuter</a> &ensp;
<a href="#soirée-mini-jeux">遊&nbsp;Mini-jeux</a> &ensp;
<a href="#à-votre-goût">彩&nbsp;Thèmes</a> &ensp;
<a href="#sécurité">守&nbsp;Sécurité</a> &ensp;
<a href="#depuis-les-sources">作&nbsp;Sources</a> &ensp;
<a href="#documentation">書&nbsp;Docs</a>
</p>

MineControl tourne sur votre PC et réunit en un seul endroit tout ce qu'il faut
pour héberger des serveurs Minecraft Java, pour vous et vos amis. Choisissez une
version et cliquez sur «&nbsp;Créer&nbsp;» : MineControl télécharge le serveur depuis sa
source officielle, le vérifie, trouve le bon Java et le démarre. Suivez-le
ensuite en direct, gérez les joueurs, sauvegardez, ajoutez des mods et
partagez-le avec vos amis, sans ligne de commande ni tutoriel de redirection de
ports.

<img src="docs/images/dashboard.png" width="100%" alt="Tableau de bord de MineControl : les serveurs, leurs lanternes et les derniers événements">

<p id="fonctionnalités"><a href="#fonctionnalités"><img src="docs/readme/fr/title-features.svg" width="100%" alt="Fonctionnalités"></a></p>

<p align="center">
<a href="docs/GUIDE.md#créer-un-serveur"><img src="docs/readme/fr/stall-servers.svg" width="408" alt="Tous les serveurs : Vanilla, Paper, Fabric, NeoForge et Forge, de source officielle, avec le bon Java."></a>
<a href="docs/GUIDE.md#gérer-un-serveur"><img src="docs/readme/fr/stall-live.svg" width="408" alt="En direct : Console, joueurs, mémoire et TPS en temps réel, et la raison d'un plantage."></a>
<a href="docs/GUIDE.md#choisir-dupliquer-ou-importer-un-monde"><img src="docs/readme/fr/stall-worlds.svg" width="408" alt="Mondes et sauvegardes : Importez une carte, sauvegardez même en pleine partie, restaurez avec chaque fichier vérifié."></a>
<a href="docs/GUIDE.md#donner-les-mods-à-ses-amis"><img src="docs/readme/fr/stall-mods.svg" width="408" alt="Mods et plugins : Modrinth et Hangar dans l'app, mises à jour proposées, et un pack prêt pour vos joueurs."></a>
<a href="docs/GUIDE.md#jouer-avec-des-amis"><img src="docs/readme/fr/stall-friends.svg" width="408" alt="Entre amis : Ouvrez votre serveur à une liste blanche et gérez-le depuis votre téléphone, en réseau privé."></a>
<a href="docs/GUIDE.md#créer-un-fallen-kingdom"><img src="docs/readme/fr/stall-evenings.svg" width="408" alt="Soirées de jeu : Menez un Fallen Kingdom, ou ouvrez un hub de mini-jeux qui tient les scores."></a>
</p>

<details id="tout">
<summary><b>Tout ce que fait MineControl, ligne par ligne</b></summary>
<br>

| Fonction | Ce qu'elle fait |
|---|---|
| **Tous les serveurs** | Vanilla, Paper, Fabric, NeoForge et Forge, pour toutes les versions de Minecraft qu'ils prennent en charge. Versions stables, snapshots et anciennes versions sont bien distinguées. |
| **Téléchargements vérifiés** | Sources officielles uniquement, empreintes publiées contrôlées. Le bon Java (Temurin) s'installe en un clic. |
| **Console en direct** | Sortie colorée, recherche, commandes avec historique. |
| **Surveillance** | Processeur, mémoire, joueurs, durée et TPS de chaque serveur, graphiques de la dernière heure, diagnostic des plantages. |
| **Joueurs** | Liste blanche, opérateurs, bannissements, expulsions, et statistiques des joueurs avec records et classements. |
| **Mondes** | Import d'une carte Java au format ZIP, duplication d'un monde et choix de celui qui se charge au prochain démarrage. |
| **Sauvegardes** | Manuelles ou programmées, même serveur lancé ; restauration vérifiée. |
| **Plugins, mods, modpacks, datapacks** | Catalogues Modrinth et Hangar, modpacks Modrinth, mises à jour proposées, mods prêts à donner aux joueurs. |
| **Optimisé d'office** | Mods de performance et options Java réglées dès la création ; le monde est pré-généré quand personne ne joue. |
| **Fallen Kingdom** | Répartissez les joueurs en équipes, jouez sur la carte Hanami à cinq camps ou importez la vôtre, placez les bases sur un plan interactif, réglez les règles et le tableau des scores, suivez la partie, gardez son bilan (kills, morts, équipe gagnante) et rejouez sur la même carte. |
| **Mini-jeux** | Un serveur prêt à jouer pour vos soirées : un hub de style japonais, vingt-cinq jeux rangés par catégorie et un classement tenu par MineControl. |
| **Discord** | Dans le salon de votre choix : un message qui dit si le serveur est ouvert, et les résultats de la soirée. |
| **Identité du serveur** | Votre icône et un message d'accueil en couleurs sur deux lignes, avec l'aperçu de la liste Multijoueur. |
| **Thèmes** | Hanami, des cerisiers éclairés par des lanternes la nuit, ou l'un des trois autres paysages, avec huit couleurs d'accent. |
| **Jouer avec des amis** | Activez la liste blanche avant d'ouvrir le port Internet par UPnP. Un accès sans liste blanche demande un accord explicite. |
| **Transfert et partage** | Le transfert privé inclut les sauvegardes et les réglages Fallen Kingdom. L'export de carte seule fournit un ZIP des dimensions standard. |
| **Fiabilité** | Relance après un plantage, redémarrage quotidien avec compte à rebours en jeu, démarrage avec MineControl. |
| **Accès à distance** | Gérez vos serveurs depuis votre téléphone par un réseau privé Tailscale, protégé par mot de passe et désactivé par défaut. |

</details>

Chaque serveur a sa page, avec sa console et ses mesures en direct :

<img src="docs/images/server.png" width="100%" alt="Page d'un serveur : console en direct et mesures">

<p id="installer"><a href="#installer"><img src="docs/readme/fr/title-install.svg" width="100%" alt="Installer"></a></p>

1. Téléchargez **`MineControl-Setup-<version>.exe`** depuis la
   [dernière release](https://github.com/Lenular91/MineControl/releases/latest).
2. Lancez-le. L'installateur n'est pas signé : si Windows affiche
   «&nbsp;Windows a protégé votre ordinateur&nbsp;», cliquez sur **Informations
   complémentaires**, puis **Exécuter quand même**.
3. MineControl s'ouvre dans sa propre fenêtre. La fermer le laisse tourner en
   arrière-plan, avec une icône près de l'horloge.

Vos serveurs, mondes et sauvegardes sont dans `%LOCALAPPDATA%\MineControl`.
Une mise à jour ne les touche pas, et la désinstallation les garde sauf si
vous demandez de les effacer.

Un mini PC sous Linux qui reste allumé ? Suivez [le guide Linux](docs/LINUX.md),
de Proxmox au serveur ouvert à vos amis.

> **La version 1.1.0 arrive.** Le décor Hanami, les mini-jeux, Fallen Kingdom et
> l'import de mondes viennent avec elle. Pour les essayer dès maintenant, lancez
> MineControl [depuis ses sources](#depuis-les-sources).

<p id="votre-premier-serveur"><a href="#votre-premier-serveur"><img src="docs/readme/fr/title-first-server.svg" width="100%" alt="Votre premier serveur"></a></p>

Ouvrez **Serveurs**, cliquez sur **Nouveau serveur**, puis :

1. choisissez le logiciel et la version de Minecraft ;
2. réglez le nom, la mémoire, le port, les joueurs, le message et l'icône ;
3. lisez et acceptez le [CLUF de Minecraft](https://aka.ms/MinecraftEULA)
   (MineControl ne l'accepte jamais à votre place) ;
4. MineControl installe tout, le serveur est prêt à démarrer.

<p align="center">
<a href="docs/images/create-server.png"><img src="docs/images/create-server.png" width="408" alt="Création d'un serveur, étape par étape"></a>
<a href="docs/images/identity.png"><img src="docs/images/identity.png" width="408" alt="Icône et message d'accueil en couleurs, avec leur aperçu"></a>
</p>

Tout est expliqué dans le [guide d'utilisation](docs/GUIDE.md).

<p id="soirée-mini-jeux"><a href="#soirée-mini-jeux"><img src="docs/readme/fr/title-minigames.svg" width="100%" alt="Soirée mini-jeux"></a></p>

Dans **Nouveau serveur**, l'onglet **Mini-jeux** installe un hub japonais, les jeux
et leurs réglages. Vos amis se connectent, puis choisissent un jeu avec la boussole
ou devant son portail, seuls ou en groupe avec `/party` :

<p align="center">
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-bedwars.svg" width="144" alt="BedWars : Protégez votre lit et détruisez ceux des autres îles."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-rush.svg" width="144" alt="Rush : Bâtissez un pont à toute vitesse et faites sauter le lit d'en face."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-shiro.svg" width="144" alt="Shiro : Grimpez au château adverse et plongez dix fois dans son bassin."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-hikabrain.svg" width="144" alt="Hikabrain : Traversez un pont étroit et touchez le lit d'en face, cinq fois."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-the-towers.svg" width="144" alt="The Towers : Traversez le vide et sautez dans le bassin d'en face, dix fois."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-gun-game.svg" width="144" alt="Gun Game : Dix armes, l'une après l'autre, jusqu'à un simple éventail."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-peinture.svg" width="144" alt="Bataille de peinture : Couvrez la feuille géante de votre couleur en trois minutes."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-banniere.svg" width="144" alt="Vol de bannière : Volez la bannière de l'autre fort et rapportez-la, trois fois."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-tnt-run.svg" width="144" alt="TNT Run : Le sol disparaît sous vos pas, le dernier debout gagne."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-spleef.svg" width="144" alt="Spleef : Cassez la neige sous les autres sans tomber vous-même."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-de-a-coudre.svg" width="144" alt="Dé à coudre : Sautez dans le bassin à tour de rôle : chaque saut laisse moins d'eau."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-block-party.svg" width="144" alt="Block Party : Dansez, puis courez sur la bonne couleur : le reste du sol disparaît."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-jump.svg" width="144" alt="Jump : Une course de sauts jusqu'à la pagode, seul ou à plusieurs."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-bateaux.svg" width="144" alt="Course de bateaux : Trois tours sur la glace, sur six pistes, jusqu'aux étoiles."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-dropper.svg" width="144" alt="Dropper : Tombez dans six puits, évitez tout et finissez dans l'eau."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-elytres.svg" width="144" alt="Course en élytres : Volez d'anneau en anneau, au-dessus de six mondes."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-hide-and-seek.svg" width="144" alt="Hide and Seek : Changez-vous en objet du village et ne bougez plus."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-murder.svg" width="144" alt="Murder : Un tueur se cache dans une auberge, démasquez-le avant qu'il soit trop tard."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-loup-garou.svg" width="144" alt="Loup-garou : Des loups parmi les villageois : débattez autour du feu, puis votez."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-hanako.svg" width="144" alt="Hanako : Tous ensemble dans une école hantée : trouvez les talismans, puis fuyez."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-kamikakushi.svg" width="144" alt="Kamikakushi : Le dernier train s'arrête en forêt. Quelqu'un compte entre les arbres."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-imposteur.svg" width="144" alt="L'imposteur : Chacun a ses tâches sur le navire, mais l'un de vous fait semblant."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-build-battle.svg" width="144" alt="Build Battle : Tout le monde construit le même thème, puis note les autres."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-pictionary.svg" width="144" alt="Pictionary : Dessinez un mot sur la grande toile, les autres le devinent."></a>
<a href="docs/GUIDE.md#créer-un-serveur-de-mini-jeux"><img src="docs/readme/fr/game-telephone.svg" width="144" alt="Téléphone dessiné : Une phrase, un dessin, une phrase : rien ne finit comme prévu."></a>
</p>

<details>
<summary>Les règles en une phrase</summary>

**PvP**

- **BedWars** : protégez votre lit et détruisez ceux des autres îles.
- **Rush** : bâtissez un pont à toute vitesse et faites sauter le lit d'en face.
- **Shiro** : grimpez au château adverse et plongez dix fois dans son bassin.
- **Hikabrain** : traversez un pont étroit et touchez le lit d'en face, cinq fois.
- **The Towers** : traversez le vide et sautez dans le bassin d'en face, dix fois.
- **Gun Game** : dix armes, l'une après l'autre, jusqu'à un simple éventail.
- **Bataille de peinture** : couvrez la feuille géante de votre couleur en trois minutes.
- **Vol de bannière** : volez la bannière de l'autre fort et rapportez-la, trois fois.

**Élimination**

- **TNT Run** : le sol disparaît sous vos pas, le dernier debout gagne.
- **Spleef** : cassez la neige sous les autres sans tomber vous-même.
- **Dé à coudre** : sautez dans le bassin à tour de rôle, chaque saut laisse moins d'eau.
- **Block Party** : dansez, puis courez sur la bonne couleur, le reste du sol disparaît.

**Parcours**

- **Jump** : une course de sauts jusqu'à la pagode, seul ou à plusieurs.
- **Course de bateaux** : trois tours sur la glace, sur six pistes, jusqu'aux étoiles.
- **Dropper** : tombez dans six puits, évitez tout et finissez dans l'eau.
- **Course en élytres** : volez d'anneau en anneau, au-dessus de six mondes.

**Mystère**

- **Hide and Seek** : changez-vous en objet du village et ne bougez plus.
- **Murder** : un tueur se cache dans une auberge, démasquez-le avant qu'il soit trop tard.
- **Loup-garou** : des loups parmi les villageois, débattez autour du feu, puis votez.
- **Hanako** : tous ensemble dans une école hantée, trouvez les talismans, puis fuyez.
- **Kamikakushi** : le dernier train s'arrête en forêt, et quelqu'un compte entre les arbres.
- **L'imposteur** : chacun a ses tâches sur un navire volant, mais l'un de vous fait semblant.

**Création**

- **Build Battle** : tout le monde construit le même thème, puis note les autres.
- **Pictionary** : dessinez un mot sur la grande toile, les autres le devinent.
- **Téléphone dessiné** : une phrase, un dessin, une phrase, et rien ne finit comme prévu.

</details>

Les jeux de PvP se jouent en 1v1, 2v2, 3v3 ou 4v4, et BedWars jusqu'à quatre
équipes (1v1v1v1, 2v2v2v2...) ; Hikabrain s'arrête au 3v3, et le Gun Game est chacun pour soi. Choisissez la taille en entrant :
plusieurs parties se jouent en même temps, chacune dans sa salle. En attendant un adversaire, vous pouvez vous entraîner contre la montre. Le
Jump, le Dropper et les courses de bateaux et d'élytres se jouent aussi seul, et le serveur garde vos meilleurs temps. Hanako et Kamikakushi aussi, si vous l'osez.

Le Dropper a six cartes, la course en élytres deux, le Jump et Hide and Seek trois chacun, dont une sombre,
inspirée des histoires d'horreur japonaises. Vous choisissez en entrant.

Dans le hub, chaque joueur a son profil : ses parties, ses victoires, ses records et 28 succès,
qui débloquent des titres, des traînées de pétales et des effets de victoire. Ils se voient, mais
n'aident jamais à gagner.

Depuis l'onglet **Soirée** du serveur, vous envoyez tout le monde au jeu suivant
et suivez les scores. Le hub affiche le classement, avec les trois meilleurs sur le podium.

<img src="docs/images/minigames.png" width="100%" alt="Création d'un serveur de mini-jeux avec les jeux inclus, rangés par catégorie">

<p id="à-votre-goût"><a href="#à-votre-goût"><img src="docs/readme/fr/title-themes.svg" width="100%" alt="À votre goût"></a></p>

MineControl s'ouvre sur **Hanami**, le jardin japonais de son hub de mini-jeux.
Sur le tableau de bord, chaque serveur a sa lanterne en papier, allumée quand il
tourne.

Envie d'une autre ambiance ? **Paramètres** propose trois autres paysages, huit
couleurs d'accent, la taille de l'interface et le contenu du tableau de bord. Le
changement est immédiat et chaque appareil garde ses choix.

<img src="docs/images/themes.png" width="100%" alt="Paramètres avec les quatre thèmes et les couleurs d'accent">

<p id="sécurité"><a href="#sécurité"><img src="docs/readme/fr/title-security.svg" width="100%" alt="Sécurité"></a></p>

- MineControl n'écoute que sur `127.0.0.1` : l'interface d'administration
  n'est jamais accessible depuis Internet.
- L'accès à distance passe par votre propre réseau privé Tailscale, avec un
  mot de passe, et reste désactivé tant que vous ne l'activez pas.
- Le CLUF de Minecraft n'est jamais accepté par quelqu'un d'autre que vous.
- Les serveurs sont lancés directement, jamais par un interpréteur de
  commandes ; les fichiers restent dans les dossiers de MineControl.
- Les actions destructrices demandent une confirmation, et un serveur est
  toujours d'abord arrêté proprement.

<p id="depuis-les-sources"><a href="#depuis-les-sources"><img src="docs/readme/fr/title-source.svg" width="100%" alt="Depuis les sources"></a></p>

Il vous faut Windows 11, [uv](https://docs.astral.sh/uv/)
(`winget install astral-sh.uv`) et Node.js 24
(`winget install OpenJS.NodeJS.LTS`). Ensuite, dans le dossier du dépôt :

```bat
start.cmd
```

La future 1.1.0 s'ouvre sur http://127.0.0.1:8791. Elle garde ses données dans
`%LOCALAPPDATA%\MineControl-preview`, à l'écart d'un MineControl installé et de
ses serveurs.

- **Votre propre dossier de données.** Si `MINECONTROL_DATA_DIR` est définie sur
  votre PC, lancez plutôt `scripts\preview.cmd`, qui ignore cette variable.
  `start.cmd` et `scripts\app.cmd` refusent le dossier standard de la version
  installée.
- **Avant une mise à niveau**, gardez une copie de vos données : la version 1.0.0
  ne peut pas rouvrir une base migrée en révision 0021.
- **Pour fabriquer l'installateur**, ajoutez
  [Inno Setup](https://jrsoftware.org/isinfo.php) et lancez
  `scripts\build-installer.cmd`. Les vérifications à lancer sont dans
  [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

<p align="center">
<a href="https://react.dev"><img src="docs/readme/stack/react.svg" alt="React"></a>
<a href="https://www.typescriptlang.org"><img src="docs/readme/stack/typescript.svg" alt="TypeScript"></a>
<a href="https://vite.dev"><img src="docs/readme/stack/vite.svg" alt="Vite"></a>
<a href="https://tailwindcss.com"><img src="docs/readme/stack/tailwind.svg" alt="Tailwind CSS"></a>
<a href="https://ui.shadcn.com"><img src="docs/readme/stack/shadcn.svg" alt="shadcn/ui"></a>
<a href="https://recharts.org"><img src="docs/readme/stack/recharts.svg" alt="Recharts"></a>
<br>
<a href="https://www.python.org"><img src="docs/readme/stack/python.svg" alt="Python"></a>
<a href="https://fastapi.tiangolo.com"><img src="docs/readme/stack/fastapi.svg" alt="FastAPI"></a>
<a href="https://docs.pydantic.dev"><img src="docs/readme/stack/pydantic.svg" alt="Pydantic"></a>
<a href="https://www.sqlalchemy.org"><img src="docs/readme/stack/sqlalchemy.svg" alt="SQLAlchemy"></a>
<a href="https://sqlite.org"><img src="docs/readme/stack/sqlite.svg" alt="SQLite"></a>
<a href="https://github.com/giampaolo/psutil"><img src="docs/readme/stack/psutil.svg" alt="psutil"></a>
</p>

<p id="documentation"><a href="#documentation"><img src="docs/readme/fr/title-documentation.svg" width="100%" alt="Documentation"></a></p>

- [Guide d'utilisation](docs/GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md) et [décisions (ADR)](docs/adr/README.md)
- [Développement](docs/DEVELOPMENT.md) et [feuille de route](docs/ROADMAP.md)
- [Spécifications](docs/SPECIFICATIONS.md)
- [Journal des versions](CHANGELOG.md) (en anglais)

<p id="licence" align="center">
<a href="#top"><img src="docs/readme/fr/farewell.svg" width="100%" alt="Le jour se lève. Vos mondes sont sauvegardés."></a>
</p>

<p align="center">
<a href="LICENSE">Licence MIT</a> © 2026 Lenular91. MineControl n'est pas affilié à Mojang Studios ni à Microsoft.<br>
Minecraft est une marque de Mojang Synergies AB.
</p>
