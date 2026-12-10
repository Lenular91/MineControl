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
