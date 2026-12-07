# 0026 – Serveurs NeoForge

- **Statut** : acceptée, implémentée (phase 19) — 2026-12-07
- **Précise** : [ADR 0024](0024-serveurs-fabric-et-mods.md) (serveurs Fabric
  et mods), [ADR 0014](0014-creation-et-cycle-de-vie-des-serveurs.md)
  (création et lancement) et [ADR 0013](0013-environnements-java-geres.md)
  (Java gérés)

## Contexte

Après Fabric, NeoForge est le loader de mods le plus demandé, surtout pour
les gros mods (technologie, magie, aventure). Contrairement à Fabric, un
serveur NeoForge ne s'assemble pas à partir de bibliothèques : NeoForge
modifie le jar de Minecraft lui-même (patchs binaires, remappage). Seul son
installateur officiel, un programme Java, sait le faire.

Choix validés :

- NeoForge d'abord, Forge plus tard ;
- MineControl peut exécuter l'installateur officiel de NeoForge, à des
  conditions strictes (ci-dessous) ;
- les mods NeoForge comme ceux de Fabric : lecture des jars, catalogue
  Modrinth, installation vérifiée, mises à jour proposées ;
- pas de modpacks NeoForge pour l'instant.

## Décision

### Versions couvertes

`services/neoforge.py` lit la liste des builds publiée par le dépôt Maven
de NeoForged (`maven.neoforged.net`), en cache une heure :

- le numéro d'un build donne sa version de Minecraft : `21.1.200` est pour
  1.21.1, `21.0.167` pour 1.21 (de 1.20.2 à 1.21.11) ; `26.3.0.119` pour 26.3
  et `26.1.1.5` pour 26.1.1 (versions par année, à partir de 26.1) ;
- les builds `-beta` sont des bêtas : seul le dernier build stable est
  installé. Une version qui n'a que des bêtas est affichée mais pas
  proposée (`neoforge_build_not_available`), comme les builds expérimentaux
  de Paper ;
- les builds de snapshots, du 1er avril ou de forme inconnue sont ignorés.

Le catalogue des versions indique pour chacune si NeoForge la couvre (filtre
`neoforge_only`). Le détail d'une version donne la disponibilité, le build
installé et la dernière bêta.

### Installation par l'installateur officiel

C'est le seul programme que MineControl exécute pendant une installation
(`services/neoforge_install.py`). Règles :

- l'installateur ne vient que de `maven.neoforged.net`, en HTTPS. Il est
  vérifié par le `.sha512` publié à côté de lui avant d'être lancé ;
- il tourne avec un Java géré par MineControl : celui que demande la version
  de Minecraft. Ce Java doit être installé **avant** la création
  (`java_not_installed` sinon), car l'installateur en a besoin tout de suite ;
- la commande est une liste d'arguments fixe (`java -jar <installateur>
  --installServer <dossier>`), jamais un shell. Il tourne dans le dossier du
  serveur, sans fenêtre ni entrée, sans `JAVA_TOOL_OPTIONS`, `_JAVA_OPTIONS`
  ni `JDK_JAVA_OPTIONS` hérités ;
- il est arrêté si l'installation est annulée ou dure plus de 15 minutes.
  C'est un installateur, pas un serveur Minecraft : rien n'est perdu ;
- il télécharge lui-même le jar de Mojang et les bibliothèques (Mojang,
  `libraries.minecraft.net`, `maven.neoforged.net`) et vérifie chacune par
  l'empreinte de son profil ;
- la réussite est vérifiée sur le disque : le fichier d'arguments de
  lancement (`libraries/net/neoforged/neoforge/<build>/win_args.txt`) doit
  exister, sinon `neoforge_install_failed` ;
- 1 Gio libre est demandé avant de commencer. L'installateur est gardé dans
  `cache/installers` le temps de son exécution, puis supprimé. Son journal
  reste dans le dossier du serveur (`neoforge-<build>-installer.jar.log`),
  pour le diagnostic.

Migration `0011` : le logiciel `neoforge` est accepté dans `servers` (la
colonne passe à 8 caractères). `loader_version` garde le build NeoForge
installé. La phase d'installation `running_installer` (« Installation de
NeoForge ») s'affiche pendant l'exécution.

### Lancement

Un serveur NeoForge démarre comme NeoForge le prévoit, mais sans son
`run.bat` : `java <options de MineControl> @libraries/net/neoforged/neoforge/<build>/win_args.txt nogui`.
La mémoire et les options Java restent celles de MineControl ;
`user_jvm_args.txt` n'est pas lu. Un serveur sans son fichier d'arguments
est « non installé ». Les orphelins NeoForge sont reconnus à cet argument
`@libraries/net/neoforged/neoforge/…`, comme les autres à `server.jar`.

### Mods

- `services/neoforge_mods.py` lit `META-INF/neoforge.mods.toml` (TOML, avec
  la bibliothèque standard, 256 Kio au plus ; le jar n'est ni exécuté ni
  extrait). NeoForge 20.2 à 20.4 lisait `META-INF/mods.toml`, qui est aussi
  celui de Forge : ce fichier compte comme un mod NeoForge, sauf s'il dépend
  de `forge` et pas de `neoforge`.
- La première entrée `[[mods]]` est le mod ; les autres, et les mods des
  jars imbriqués (`META-INF/jarjar/metadata.json`, lus en mémoire, un niveau,
  32 Mio chacun), sont fournis par lui.
- Dépendances `[[dependencies.<id>]]` : `type = "required"` (ou
  `mandatory = true` dans les fichiers anciens) est obligatoire, `optional`
  facultative. Une dépendance côté joueurs seulement (`side = "CLIENT"`)
  n'est pas vérifiée. `minecraft`, `neoforge`, `fml`, `javafml` et `java`
  sont fournis par le serveur.
- `version = "${file.jarVersion}"` est lu dans l'`Implementation-Version`
  du manifeste du jar.
- Un jar Fabric, Quilt ou Forge est signalé « fait pour un autre loader ».
- Le descripteur ne dit pas de façon fiable si un mod est réservé aux
  joueurs : cela vient de Modrinth, jamais d'une supposition.
- Le reste est le code des mods Fabric (ADR 0024) : activation par
  `.jar.disabled`, suppression confirmée, catalogue Modrinth
  (`NEOFORGE_CATALOG`, loader `neoforge`, sans les mods réservés aux
  joueurs), installation vérifiée par le sha512 (un jar d'un autre loader
  est refusé), mises à jour proposées, ce que chaque mod demande aux joueurs.

### Interface

- **Assistant de création** : carte NeoForge à côté de Vanilla, Paper et
  Fabric, grisée pour une version non couverte ou qui n'a que des bêtas.
  Tant que le Java du serveur n'est pas installé, « Suivant » reste bloqué
  et « Installer Java » est proposé. Le récapitulatif donne le build NeoForge.
- **Onglet Mods** à la place de l'onglet Plugins, avec les textes de NeoForge
  (`neoforge.mods.toml`, autres loaders).

## Options écartées

- **Construire le serveur sans l'installateur** (appliquer les patchs
  nous-mêmes) : c'est réécrire l'installateur de NeoForge, et suivre chacun
  de ses changements.
- **Lancer `run.bat`** : un script passerait par un shell et lirait
  `user_jvm_args.txt`, qui échappe aux réglages de MineControl.
- **Proposer les bêtas** : NeoForge les publie pour les tests ; un serveur
  qu'on veut garder mérite un build stable.
- **Installer Java pendant la création** : l'installation attendrait un
  autre téléchargement long ; mieux vaut le montrer et le demander avant.
- **Forge** : même principe d'installateur, mais un autre format de mods et
  de versions. Il viendra plus tard.

## Conséquences

- MineControl exécute un programme téléchargé, l'installateur de NeoForge,
  mais seulement vérifié, avec un Java géré, des arguments fixes et une
  limite de temps. Les serveurs eux-mêmes ne sont toujours lancés qu'à la
  demande de l'utilisateur, après l'EULA.
- Les sources de confiance s'étendent à `maven.neoforged.net`, et à ce que
  l'installateur télécharge lui-même.
- Un serveur NeoForge prend plus de place qu'un serveur Fabric (environ
  140 Mo de bibliothèques).
- Les modpacks NeoForge et Forge restent à faire.
