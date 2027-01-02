# Décisions d'architecture (ADR)

Chaque fichier consigne une décision : son contexte, la décision elle-même et
ses conséquences. Une décision n'est pas réécrite : si elle change, on ajoute
un nouvel ADR qui remplace l'ancien.

| N° | Décision | Statut |
|---|---|---|
| [0001](0001-format-des-adr.md) | Consigner les décisions en ADR | Acceptée |
| [0002](0002-cycle-de-vie-des-serveurs.md) | Les serveurs s'arrêtent avec MineControl ; orphelins détectés au démarrage | Acceptée, implémentée |
| [0003](0003-dossier-de-donnees.md) | Données dans `%LOCALAPPDATA%\MineControl`, configurable | Acceptée |
| [0004](0004-outillage-et-dependances.md) | uv, versions verrouillées, TypeScript 6.0 | Acceptée |
| [0005](0005-protection-api-locale.md) | Protection de l'API locale par `Host` et `Origin` | Acceptée |
| [0006](0006-sqlite-et-migrations.md) | SQLite synchrone, migrations au démarrage avec copie | Acceptée |
| [0007](0007-origine-unique-en-production.md) | Le backend sert l'interface compilée | Acceptée |
| [0008](0008-java-adoptium.md) | Java Temurin (Adoptium), détection et installation automatiques | Acceptée, implémentée |
| [0009](0009-catalogue-des-versions.md) | Catalogue : toutes les versions ayant un serveur, avec leur statut | Acceptée, implémentée |
| [0010](0010-processus-java-sous-windows.md) | Processus Java sous Windows (isolation, stop, MSMP, orphelins) | Acceptée, implémentée |
| [0011](0011-modele-de-donnees-des-serveurs.md) | Modèle de données des serveurs, règles métier et erreurs | Acceptée |
| [0012](0012-sources-et-cache-du-catalogue.md) | Sources officielles, cache et règles de classement du catalogue | Acceptée |
| [0013](0013-environnements-java-geres.md) | Java gérés uniquement, plus petite LTS suffisante, installation vérifiée | Acceptée |
| [0014](0014-creation-et-cycle-de-vie-des-serveurs.md) | Création, EULA explicite, démarrage, arrêt forcé confirmé, orphelins, pare-feu expliqué | Acceptée, implémentée |
| [0015](0015-console-temps-reel.md) | Console : WebSocket en lecture seule avec reprise, `latest.log`, commandes REST, `stop` géré, historique SQLite | Acceptée, implémentée |
| [0016](0016-monitoring-des-serveurs.md) | Monitoring : mesures toutes les 5 s en mémoire (1 h), joueurs par MSMP sinon estimés par la console, TPS à la demande ([ADR 0021](0021-diagnostic-et-performances.md)) | Acceptée, implémentée |
| [0017](0017-gestion-des-joueurs.md) | Joueurs : listes lues dans les fichiers de Minecraft, modifiées par commandes console vérifiées sur un serveur en marche, puis relues | Acceptée, implémentée |
| [0018](0018-sauvegardes.md) | Sauvegardes : `.zip` du dossier sans le jar, serveur en marche par `save-off`/`save-all flush`, automatiques avec rétention, restauration vérifiée et réversible | Acceptée, implémentée |
| [0019](0019-configuration-et-fichiers.md) | Configuration et fichiers : `server.properties` en formulaire typé plus clés libres, gestionnaire de fichiers confiné au dossier du serveur, mondes en lecture seule serveur en marche | Acceptée, implémentée |
| [0020](0020-plugins-paper.md) | Plugins Paper : Modrinth et Hangar, installation vérifiée par l'empreinte publiée, désactivation par `.jar.disabled`, mises à jour proposées jamais automatiques ; catalogue par catégories, trié, sans doublons, avec icônes (phase 15) | Acceptée, implémentée |
| [0021](0021-diagnostic-et-performances.md) | Diagnostic des plantages par règles locales, TPS mesuré sur clic (`tps`, `tick query`), options Java optimisées par défaut pour les nouveaux serveurs, recommandations appliquées sur clic | Acceptée, implémentée |
| [0022](0022-design-system.md) | Design system : jetons du thème, bloc par serveur, notifications pour ce qui se termine en arrière-plan, confirmations destructrices en boîte de dialogue, mobile à 375 px, contrastes calculés en CI | Acceptée, implémentée |
| [0023](0023-fiabilite-en-marche.md) | Fiabilité en marche : relance après un plantage (3 en 10 min), redémarrage quotidien avec compte à rebours dans le chat, démarrage avec MineControl sans jamais accepter l'EULA ; tout désactivé par défaut | Acceptée, implémentée |
| [0024](0024-serveurs-fabric-et-mods.md) | Serveurs Fabric et mods : bibliothèques Maven vérifiées et `server.jar` écrit par MineControl (migration `0009`), mods lus dans `fabric.mod.json` avec leurs jars imbriqués, catalogue Modrinth sans les mods réservés aux joueurs, Fabric API à la création sans jamais bloquer | Acceptée, implémentée |
| [0025](0025-modpacks-modrinth.md) | Modpacks Modrinth (`.mrpack`, Fabric seul) : pack vérifié avant tout, serveur au loader exact du pack (migration `0010`), mise à jour après sauvegarde qui garde les changements de l'utilisateur, pack exact donné aux joueurs | Acceptée, implémentée |
| [0026](0026-serveurs-neoforge.md) | Serveurs NeoForge : builds stables seulement, installateur officiel vérifié par sha512 et lancé avec un Java géré, des arguments fixes et une limite de temps (migration `0011`), lancement par `win_args.txt`, mods lus dans `neoforge.mods.toml`, catalogue Modrinth NeoForge | Acceptée, implémentée |
| [0027](0027-serveurs-forge.md) | Serveurs Forge (Minecraft 1.13 et plus) : builds recommandés seulement, même installateur vérifié que NeoForge (code commun, migration `0012`), lancement par `win_args.txt` (1.17+) ou par le jar de Forge (1.13 à 1.16.5), mods lus dans `mods.toml`, catalogue Modrinth Forge | Acceptée, implémentée |
| [0028](0028-modpacks-neoforge-et-forge.md) | Modpacks NeoForge et Forge : le pack donne le loader du serveur et sa version exacte (publiée et vérifiée), fichiers des installateurs protégés, changement de loader refusé à la mise à jour, installateur relancé pour une nouvelle version, catalogue Modrinth filtré par loader | Acceptée, implémentée |
| [0029](0029-installation-windows.md) | Installation sur Windows : installateur Inno Setup en français, Python embarquable vérifié et dépendances exactes de `uv.lock`, lancement sans console avec une icône près de l'horloge, une instance par session, « Démarrer avec Windows » désactivé par défaut, données jamais effacées sans accord | Acceptée, implémentée |
| [0030](0030-fenetre-application.md) | Fenêtre d'application intégrée (pywebview, WebView2) : la croix cache la fenêtre, l'icône la réaffiche, un second lancement la montre par un événement Windows, taille et position retenues, téléchargements et liens externes gérés, repli sur le navigateur | Acceptée, implémentée |
| [0031](0031-acces-a-distance.md) | Accès à distance par Tailscale Serve vers 127.0.0.1 : nom Tailscale accepté seulement si activé, mot de passe scrypt et sessions par cookie sécurisé, essais limités, réglages depuis le PC seulement, commandes Tailscale fixes, page guidée en 5 étapes (migration `0013`) | Acceptée, implémentée |
| [0032](0032-jouer-avec-des-amis.md) | Jouer avec des amis : option par serveur (migration `0014`), port ouvert sur la box par UPnP tant que le serveur tourne (recherche sur chaque carte du réseau local, bail d'une heure renouvelé, port suivant si pris, restes retirés au lancement), adresse à copier, bouton pare-feu par la confirmation de Windows, depuis le PC seulement | Acceptée, implémentée |
| [0033](0033-statistiques-des-joueurs.md) | Statistiques des joueurs lues dans `<monde>/stats` (anciens et nouveaux formats, fichiers limités à 5 Mo), photos quotidiennes compressées (migration `0015`) pour les périodes semaine et mois, noms français de la traduction officielle vérifiée par sha1, onglet avec records, classement et fiche | Acceptée, implémentée |
| [0034](0034-datapacks.md) | Datapacks depuis Modrinth sur tous les serveurs dès la 1.13 : `.zip` vérifié par SHA-512 dans `<monde>/datapacks/`, désactivation sans chargement possible, génération du monde repérée, `reload` par « Appliquer maintenant » ou redémarrage pour la génération (migration `0016`) | Acceptée, implémentée |
| [0035](0035-export-import-serveur.md) | Exporter et importer un serveur : un `.minecontrol.zip` par serveur (sauvegarde fraîche, toutes les sauvegardes, statistiques, catalogue), noms d'entrées vérifiés, tout contrôlé avant la création, ajustements nom, port et mémoire, CLUF jamais repris, rien ne reste après un échec | Acceptée, implémentée |
| [0036](0036-logos.md) | Logos : « M » en pixels dans un bloc hexagonal pour MineControl (menu, favicon, icône Windows 16 à 256 px), pousse en pixels pour Vanilla, logos officiels de Paper, Fabric, NeoForge et Forge livrés avec l'application et jamais modifiés, halo violet d'un serveur en marche | Acceptée, implémentée |
| [0037](0037-partage-des-mods.md) | Partager les mods avec les joueurs : jars activés reconnus sur Modrinth par sha512, côté joueurs pour cocher ou exclure, jars inconnus joints, mods réservés aux joueurs d'un modpack ajoutés ; `.mrpack` relu avant d'être proposé et `.zip` avec LISEZMOI, préparés dans `cache/shares/` (24 h), avertissement au-delà de 10 Mo | Acceptée, implémentée |
| [0038](0038-serveur-optimise.md) | Serveur optimisé dès la création : Lithium, FerriteCore, Krypton et ModernFix selon le loader (SHA-512, jamais d'échec de l'installation), Vanilla optimisé sur Fabric sans rien chez les joueurs (migration `0017`), `sync-chunk-writes=false` et `view-distance=12` si absents, route `catalog/performance` pour l'assistant | Acceptée, implémentée |
| [0039](0039-pre-generation.md) | Pré-génération du monde par Chunky (SHA-512) : courte préparation à la création si le CLUF est accepté (45 s, « Passer »), puis génération quand le serveur est vide, en pause dès qu'un joueur arrive (reprise après 1 min), zone de 1 000 à 5 000 blocs, carte sur la page du serveur (migration `0018`) | Acceptée, implémentée |
| [0040](0040-identite-du-serveur.md) | Identité du serveur : icône recadrée dans l'app et refaite par Pillow en PNG 64 × 64 (`server-icon.png`, `icon_version`), montrée aussi dans MineControl ; MOTD sur deux lignes avec les 16 couleurs et les styles (codes `&`, stockés en `§`, 256 caractères, migration `0019`), « Centrer » et aperçu de la liste Multijoueur | Acceptée, implémentée |
| [0041](0041-versions-et-releases.md) | Versions et releases : semver, version unique dans `backend/pyproject.toml` (installateur, `/health`, `package.json` vérifié par un test), tag `vX.Y.Z` sur le commit de fusion, release GitHub avec installateur, SHA-256 et `CHANGELOG.md` | Acceptée |
| [0042](0042-fallen-kingdom.md) | Fallen Kingdom : serveur Paper avec le plugin FallenKingdom (Modrinth, ni modifié ni livré), trois combats (récent, récent avec OldCombatMechanics en combat 1.8 pour tous, 1.8.8), carte et équipes selon les joueurs prévus (modifiables à tout moment), commandes `/fk` construites de parts vérifiées, bases posées par un lien cliquable envoyé au maître du jeu, état de la partie lu en console, sauvegarde « Avant la partie » pour rejouer (migration `0020`) | Acceptée, implémentée |
| [0043](0043-stabilisation.md) | Reprise après interruption, transfert privé, partage de carte, révocation des accès et profil d’essai | Implémentée sur la branche de stabilisation |
| [0044](0044-personnalisation.md) | Préférences locales de l’interface, du tableau de bord et de la console | Implémentée sur la branche de personnalisation |
| [0045](0045-bibliotheque.md) | Bibliothèque et raccourcis des serveurs | Implémentée |
| [0046](0046-mondes.md) | Import et choix des mondes locaux | Implémentée |
| [0047](0047-fallen-kingdom.md) | Contrôles de partie, plans et outils du maître du jeu | Implémentée sur la branche Fallen Kingdom |
| [0048](0048-soiree-fk.md) | Cartes aménagées, composition des équipes, ATH et événements temporisés | Implémentée sur la branche de phase 40 |
| [0049](0049-carte-fk.md) | Terrain Java, détection des bases et parcours du maître du jeu | Implémentée sur la branche de phase 41 |
| [0050](0050-organisation-fk.md) | Parcours après création et coffres à crocheter | Implémentée sur la branche de phase 42 |
| [0051](0051-suivi-fk.md) | Suivi des joueurs et vérification des coffres FK | Implémentée sur la branche de phase 43 |
| [0052](0052-chargement-bases-fk.md) | Chargement des bases avant une partie FK | Implémentée sur la branche de phase 44 |
| [0053](0053-mini-jeux.md) | Serveur de mini-jeux | Implémentée sur la branche de phase 45 |
| [0054](0054-panneau-soiree.md) | Panneau de soirée des mini-jeux | Implémentée sur la branche de phase 46 |
| [0055](0055-jump.md) | Jump : course chronométrée des mini-jeux | Implémentée sur la branche de phase 47 |
| [0056](0056-hide-and-seek.md) | Hide and Seek : joueurs changés en objets d'un village | Implémentée sur la branche de phase 48 |
| [0057](0057-theme-hanami.md) | Hanami : thème par défaut, logo en lanterne et une lanterne par serveur selon son état | Implémentée sur la branche `feat/theme-hanami` |
| [0058](0058-murder.md) | Murder : un tueur, un détective et des innocents dans une auberge japonaise | Implémentée sur la branche `feat/murder` |
| [0059](0059-loup-garou.md) | Loup-garou : rôles secrets, nuits et votes dans un hameau japonais | Implémentée sur la branche `feat/loup-garou` |
| [0060](0060-build-battle.md) | Build Battle : construire sur un thème, visiter et noter | Implémentée sur la branche `feat/build-battle` |
| [0061](0061-dropper-de-a-coudre.md) | Dropper et Dé à coudre : chute dans six puits et sauts à tour de rôle dans un bassin | Implémentée sur la branche `feat/dropper-de-a-coudre` |
| [0062](0062-jeux-pvp.md) | BedWars, Rush, The Towers et Hikabrain : jeux par équipes à l'épée, boussole par catégories | Implémentée sur la branche `feat/jeux-jcj` |
| [0063](0063-salles-et-tailles.md) | Jeux de PvP : choix de la taille des équipes, plusieurs salles et nouveaux personnages | Implémentée sur la branche `feat/modes-jcj` |
| [0064](0064-rush-towers-classiques.md) | Rush et The Towers selon les règles classiques, Shiro, blocs refusés aussitôt | Implémentée sur la branche `feat/jcj-classiques` |
| [0065](0065-linux.md) | MineControl sur Linux : paquet complet, service systemd, accès par tunnel SSH puis Tailscale | Implémentée sur la branche `feat/linux` |
| [0066](0066-java-des-paquets-linux.md) | Java des paquets Linux, utilisé sur place quand l'utilisateur le choisit | Implémentée sur la branche `feat/java-debian` |
| [0067](0067-carte-fk-hanami.md) | Hanami, les cinq jardins : une carte Fallen Kingdom à cinq camps livrée avec MineControl, en 1.8 et en version récente | Implémentée sur la branche `feat/carte-fk-hanami` |
| [0068](0068-bilan-fallen-kingdom.md) | Bilan d'une partie de Fallen Kingdom : kills, morts, salles capturées et équipe gagnante | Implémentée sur la branche `feat/classement-et-bilan` |
| [0069](0069-choix-de-la-carte.md) | Plusieurs cartes pour le Dropper, le Jump et Hide and Seek, choisies au portail, avec un record par carte | Implémentée sur la branche `feat/cartes-mini-jeux` |
| [0070](0070-cartes-en-structures.md) | Cartes des mini-jeux livrées en structures : moitié moins de mémoire occupée | Implémentée sur la branche `feat/cartes-mini-jeux` |
| [0071](0071-groupes-et-liste-des-joueurs.md) | Groupes de joueurs avec `/party`, et une liste des joueurs lisible dans tous les jeux | Implémentée sur la branche `feat/groupes-et-tab` |
| [0072](0072-titres-des-joueurs.md) | Titres devant le pseudo : fondateur et admins des mini-jeux, maître du jeu d'un Fallen Kingdom | Implémentée sur la branche `feat/titres` |
| [0073](0073-menu-du-fondateur.md) | Menu du fondateur dans le jeu : envoyer, rappeler, lancer, arrêter, annoncer, rejoindre ou expulser | Implémentée sur la branche `feat/menu-fondateur` |
| [0074](0074-hanako.md) | Hanako, un jeu d'horreur en équipe dans une école abandonnée, sans mod | Implémentée sur la branche `feat/ecole` |
| [0075](0075-discord-webhook.md) | État du serveur et résultats de la soirée sur Discord, par un webhook | Implémentée sur la branche `feat/discord-webhook` |
| [0076](0076-kamikakushi.md) | Kamikakushi, une aventure d'horreur en chapitres, dans un train puis une forêt | Implémentée sur la branche `feat/kamikakushi` (chapitres 1 et 2) |
| [0077](0077-creatures-et-enigmes.md) | Créatures sculptées sans mod pour les deux jeux d'horreur, énigmes et course limitée dans Kamikakushi | Implémentée sur la branche `feat/modeles-horreur` |
| [0078](0078-protection-hub-et-carte-fk.md) | Hub des mini-jeux et carte Fallen Kingdom protégés de tous, opérateurs compris | Implémentée sur la branche `feat/profil-et-protection` |
| [0079](0079-profil-et-succes.md) | Profil du joueur, succès et récompenses visuelles dans les mini-jeux | Implémentée sur la branche `feat/profil-et-protection` |
| [0080](0080-course-de-bateaux.md) | Course de bateaux sur glace, à travers un jardin japonais | Implémentée sur la branche `feat/profil-et-protection` |
| [0081](0081-kamikakushi-la-suite.md) | Kamikakushi, chapitres 3 à 6 : le village, la maison du médecin, l'arbre et la fuite | Implémentée sur la branche `feat/profil-et-protection` |
| [0082](0082-quartiers-du-hub.md) | Un quartier du hub par catégorie de jeux, avec des places libres pour les prochains | Implémentée sur la branche `feat/hub-quartiers` |
| [0083](0083-messages-de-kamikakushi.md) | Kamikakushi : messages importants au milieu de l'écran, et un carnet qui les garde | Implémentée sur la branche `feat/hub-quartiers` |
| [0084](0084-parures-du-fondateur.md) | Un titre, une traînée et un effet de victoire pour le fondateur seul | Implémentée sur les branches `feat/hub-quartiers` et `feat/ailes-et-place` |
| [0085](0085-grande-place-du-hub.md) | Une grande place pour le hub, tous les jeux autour, un côté par catégorie | Implémentée sur la branche `feat/ailes-et-place` |
| [0086](0086-block-party.md) | Block Party : une piste de danse, une couleur à rejoindre avant que le sol disparaisse | Implémentée sur la branche `feat/elytres-et-block-party` |
| [0087](0087-course-en-elytres.md) | Course en élytres : deux grandes cartes, des anneaux, un vol vérifié à la construction | Implémentée sur la branche `feat/elytres-et-block-party` |
| [0088](0088-gun-game.md) | Gun Game : dix armes, chacun pour soi, dans un quartier de forgerons | Implémentée sur la branche `feat/elytres-et-block-party` |
| [0089](0089-bataille-de-peinture.md) | Bataille de peinture : deux équipes sur une feuille géante, comptée bloc par bloc | Implémentée sur la branche `feat/elytres-et-block-party` |
| [0090](0090-vol-de-banniere.md) | Vol de bannière : deux forts, deux saisons, quatre chemins et un souterrain | Implémentée sur la branche `feat/elytres-et-block-party` |
| [0091](0091-pictionary.md) | Pictionary : une toile peinte à distance, des mots au choix, des réponses jamais exécutées | Implémentée sur la branche `feat/elytres-et-block-party` |
| [0092](0092-telephone-dessine.md) | Téléphone dessiné : phrases et dessins de main en main, puis un théâtre qui raconte tout | Implémentée sur la branche `feat/elytres-et-block-party` |
| [0093](0093-l-imposteur.md) | L'imposteur : tâches, sabotages, passages et votes dans un palais | Implémentée sur la branche `feat/elytres-et-block-party` |
| [0094](0094-rejouer-et-combat-ancien.md) | Rejouer tout de suite, titres cachés en combat, et le combat d'avant la 1.9 | Implémentée sur la branche `feat/elytres-et-block-party` |
| [0095](0095-records-et-classement-general.md) | Auteur des records des parcours, classement général à côté de celui de la soirée | Implémentée sur la branche `feat/records-et-classement-general` |
| [0096](0096-six-pistes-de-bateau.md) | Six pistes de bateau jouables en même temps, classement général sur la grande place | Implémentée sur la branche `feat/pistes-de-bateau-et-classement-hub` |
| [0097](0097-six-cartes-elytres.md) | Six cartes d'élytres, réparations des arènes par structures | Implémentée sur la branche `feat/quatre-cartes-elytres` |
| [0098](0098-l-imposteur-sur-un-navire.md) | L'imposteur sur un navire volant : seize tâches, alertes, miroirs et exil | Implémentée sur la branche `feat/imposteur-navire` |
| [0099](0099-cartes-endormies.md) | Les cartes des mini-jeux dorment quand personne n'y joue, et s'éveillent en moins d'une seconde | Implémentée sur la branche `feat/cartes-endormies` |
| [0100](0100-travail-des-arenes.md) | Le travail du serveur ne dépend plus du nombre d'arènes, code commun écrit une seule fois | Implémentée sur la branche `feat/cartes-endormies` |
| [0101](0101-des-arenes-par-centaines.md) | Jusqu'à 999 arènes, place de chacune figée, code partagé entre les cartes d'un jeu | Implémentée sur la branche `feat/cartes-endormies` |
| [0102](0102-des-classements-qui-suivent-les-manches.md) | Les classements suivent les manches au lieu de les relire toutes, sans rien écrire de plus | Implémentée sur la branche `feat/cartes-endormies` |
| [0103](0103-mises-a-jour-sures.md) | Mises à jour tout ou rien, même après une coupure, avec journal et retour à la version précédente | Implémentée sur la branche `feat/cartes-endormies` |
| [0104](0104-diagnostic-d-un-serveur.md) | Un diagnostic permanent par RCON local : rythme, mémoire, mondes, arènes, ralentissements et anomalies | Implémentée sur la branche `feat/cartes-endormies` |
| [0105](0105-des-robots-pour-les-mini-jeux.md) | Des robots jouent aux 25 mini-jeux sur un serveur d'essai : fins, abandons, triches, pannes, mémoire et performances | Implémentée sur la branche `feat/cartes-endormies` |
| [0106](0106-generateur-range-par-jeu.md) | Le générateur de Hanami rangé par jeu : une fiche par jeu, des outils communs, un cache des cartes facultatif, rien de changé pour les joueurs | Implémentée sur la branche `refactor/generateur-hanami` |
| [0107](0107-des-menus-sans-limite.md) | Des menus sans limite pour Hanami : accueil, onglets, pages, favoris, guides au hub, et un coût qui ne dépend plus du nombre de jeux | Implémentée sur la branche `feat/menus-dynamiques` |
| [0108](0108-des-fenetres-en-morceaux.md) | Des fenêtres faites de morceaux dessinés : bandeaux, cadres, icônes et lettres partagés, titre lisible sans le pack | Implémentée sur la branche `feat/refonte-menus` : toutes les fenêtres |
