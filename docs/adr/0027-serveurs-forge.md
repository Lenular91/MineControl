# 0027 – Serveurs Forge

- **Statut** : acceptée, implémentée (phase 20) — 2026-12-08
- **Précise** : [ADR 0026](0026-serveurs-neoforge.md) (serveurs NeoForge),
  dont elle reprend le principe, et [ADR 0024](0024-serveurs-fabric-et-mods.md)
  (mods)
- **Remplacée en partie par** : [ADR 0036](0036-logos.md) (logo officiel
  de Forge au lieu du bloc « acier trempé »)

## Contexte

Forge est le loader historique des gros mods, et beaucoup de modpacks
populaires restent sur Forge (1.16.5, 1.18.2, 1.20.1…). Comme NeoForge, il
modifie le jar de Minecraft et ne s'installe que par son installateur
officiel. Le code de la phase 19 en fait l'essentiel.

Choix validés :

- seuls les builds **recommandés** de Forge sont installés ;
- Forge à partir de **Minecraft 1.13** : avant, les mods se décrivent dans
  `mcmod.info`, un format peu fiable, et l'installation est différente ;
- mêmes conditions que pour NeoForge pour exécuter l'installateur.

## Décision

### Versions couvertes

`services/forge.py` lit `promotions_slim.json` sur
`files.minecraftforge.net`, en cache une heure. Forge y marque, pour chaque
version de Minecraft, un build `recommended` et un build `latest` :

- seul le build recommandé est installé. Une version qui n'a qu'un build
  `latest` (par exemple 26.1.1 en décembre 2026) est affichée mais pas
  proposée (`forge_build_not_available`) ;
- une version avant 1.13 est couverte par Forge, mais pas par MineControl :
  elle est signalée comme telle (`not_supported`), jamais cachée ;
- les clés d'une autre forme (pré-versions, `1.7.10_pre4`…) et les numéros
  de build inattendus sont ignorés.

Le catalogue des versions gagne un champ `forge` et un filtre `forge_only`.
Le détail d'une version donne la disponibilité (`available`, `latest_only`,
`not_supported`, `unavailable`, `unknown`), le build recommandé et le dernier
build s'il est différent.

### Installation

Le code de l'installateur NeoForge est devenu commun
(`services/loader_install.py`). NeoForge et Forge n'en diffèrent que par leur
dépôt et le nom de leurs erreurs. Mêmes règles :

- l'installateur ne vient que de `maven.minecraftforge.net`, en HTTPS, et
  est vérifié par le `.sha512` publié à côté de lui avant d'être lancé ;
- il tourne avec le Java géré du serveur, installé **avant** la création
  (`java_not_installed`), par une liste d'arguments fixe (`java -jar
  <installateur> --installServer <dossier>`), sans shell, sans
  `JAVA_TOOL_OPTIONS` hérité, et 15 minutes au plus ;
- il télécharge lui-même, en les vérifiant, le jar de Mojang et les
  bibliothèques (`libraries.minecraft.net`, `maven.minecraftforge.net`) ;
- la réussite est vérifiée sur le disque. Sinon `forge_install_failed`, et
  le journal `forge-<mc>-<build>-installer.jar.log` reste dans le dossier.

Forge nomme ses builds d'après Minecraft (`1.20.1-47.4.28`). MineControl garde
le build seul (`47.4.28`) comme `loader_version`. Migration `0012` : le
logiciel `forge` est accepté dans `servers`.

### Lancement

Ce que l'installateur écrit dépend de la version, vérifié par de vraies
installations :

- **Minecraft 1.17 et plus** :
  `libraries/net/minecraftforge/forge/<mc>-<build>/win_args.txt`. Le
  serveur démarre par `java <options> @…/win_args.txt nogui`, comme le
  `run.bat` officiel, mais sans lui ;
- **Minecraft 1.13 à 1.16.5** : le jar `forge-<mc>-<build>.jar` dans le
  dossier du serveur, lancé par `java <options> -jar forge-<mc>-<build>.jar
  nogui`.

La mémoire et les options Java restent celles de MineControl ;
`user_jvm_args.txt` n'est pas lu. Les orphelins Forge sont reconnus à leur
fichier d'arguments ou à leur jar Forge.

### Mods

Le lecteur de NeoForge est devenu commun (`services/toml_mods.py`) :

- un mod Forge se décrit dans `META-INF/mods.toml`, lu comme pour NeoForge
  (premier `[[mods]]`, jars imbriqués, dépendances côté serveur,
  `${file.jarVersion}`) ;
- un jar NeoForge (`neoforge.mods.toml` seul, ou un `mods.toml` qui dépend
  de `neoforge` et pas de `forge`), Fabric ou Quilt est « fait pour un autre
  loader ». Un jar qui porte les deux descripteurs est lu comme un mod Forge ;
- `minecraft`, `forge`, `fml`, `javafml` et `java` sont fournis par le
  serveur ;
- catalogue Modrinth `FORGE_CATALOG` (loader `forge`, sans les mods réservés
  aux joueurs), installation vérifiée, mises à jour proposées, comme pour les
  autres loaders.

### Interface

- **Assistant de création** : carte Forge, grisée ou expliquée selon la
  disponibilité ; « Suivant » attend le Java du serveur ; le récapitulatif
  donne le build recommandé.
- **Onglet Mods** à la place de l'onglet Plugins, avec les textes de Forge.
- Bloc des serveurs Forge : « acier trempé » (`--block-forge`).

## Options écartées

- **Builds `latest`** : Forge recommande lui-même ses builds stables ; un
  serveur qu'on veut garder mérite celui-là.
- **Forge avant 1.13** : `mcmod.info` n'est souvent pas à jour, et ces
  versions tournent sous Java 8 avec un installateur différent. Possible
  plus tard, comme une phase à part.
- **Le jar « shim » des versions récentes** : il existe pour les hébergeurs.
  Le fichier d'arguments est ce que le `run.bat` officiel utilise.
- **Lancer `run.bat`** : un shell, et `user_jvm_args.txt` hors des réglages
  de MineControl.

## Conséquences

- Un seul code d'installation par installateur officiel, et un seul lecteur
  de `mods.toml`, servent NeoForge et Forge.
- Les sources de confiance s'étendent à `files.minecraftforge.net` et
  `maven.minecraftforge.net`, et à ce que l'installateur de Forge télécharge
  lui-même.
- Un serveur Forge 1.16.5 demande Java 8 ; MineControl le propose comme tout
  autre Java géré.
- Les modpacks NeoForge et Forge restent à faire.
