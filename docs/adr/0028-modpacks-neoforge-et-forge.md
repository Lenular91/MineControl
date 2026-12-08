# 0028 – Modpacks NeoForge et Forge

- **Statut** : acceptée, implémentée (phase 21) — 2026-12-08
- **Précise** : [ADR 0025](0025-modpacks-modrinth.md) (modpacks Modrinth),
  qui ne couvrait que Fabric, [ADR 0026](0026-serveurs-neoforge.md) et
  [ADR 0027](0027-serveurs-forge.md) (installateurs officiels)

## Contexte

Les serveurs NeoForge et Forge existent depuis les phases 19 et 20, mais un
modpack ne pouvait créer qu'un serveur Fabric. La plupart des gros modpacks
de Modrinth sont pourtant sur NeoForge ou Forge (1.20.1, 1.21.1…). Le format
`.mrpack` est le même : seule la dépendance de loader change (`neoforge`,
`forge` au lieu de `fabric-loader`).

Choix validés :

- un pack donne le loader du serveur, avec **sa version exacte** ;
- Forge à partir de Minecraft 1.13, comme pour les serveurs Forge ;
- une mise à jour qui change la version du loader relance l'installateur
  officiel, après la sauvegarde.

## Décision

### Lecture du pack

`services/modpacks.py` reconnaît `fabric-loader`, `neoforge` et `forge` :

- le loader du pack devient le logiciel du serveur ;
- un pack Quilt, ou un pack qui demande deux loaders, est refusé ;
- un pack Forge pour Minecraft avant 1.13, ou pour une pré-version, est
  refusé avec la raison (`modpack_loader_unsupported`) ;
- en plus des fichiers déjà protégés, un pack n'écrit jamais ce que les
  installateurs posent à la racine du serveur : `run.bat`, `run.sh`,
  `user_jvm_args.txt`, et les jars `forge-*`, `neoforge-*` et
  `minecraft_server*`. Un mod nommé `forge-…` dans `mods/` reste écrit.

### Version exacte du loader

Le serveur reçoit la version du loader que le pack demande, même si
MineControl n'aurait pas choisi celle-là : ni la dernière version stable de
NeoForge, ni la version recommandée de Forge. Le pack a été testé avec elle.

- Dès la réception du pack, la version doit avoir la bonne forme et être
  publiée : pour NeoForge, elle doit correspondre à la version de Minecraft
  du pack ; pour NeoForge et Forge, l'installateur et son `.sha512` doivent
  exister sur le dépôt officiel. Sinon `neoforge_build_not_found` ou
  `forge_build_not_found`, et le pack est oublié.
- L'installation passe par le même installateur vérifié que les serveurs
  NeoForge et Forge. Elle attend le Java géré du serveur
  (`java_not_installed`). Les fichiers du pack sont posés ensuite.

### Mise à jour

- Une nouvelle version du pack qui change de loader est refusée
  (`modpack_loader_change`) : les mods ne se chargeraient pas. Il faut créer
  un nouveau serveur.
- Une nouvelle version qui change la version de NeoForge ou de Forge
  relance l'installateur officiel avec la nouvelle version. Cela se fait
  après la sauvegarde et avant les fichiers du pack. Le Java du serveur est
  vérifié avant toute modification. Les bibliothèques de l'ancienne version
  restent dans `libraries/`, inutilisées.

### Catalogue Modrinth

- La recherche couvre les modpacks Fabric, NeoForge et Forge, ou un seul
  loader avec le filtre `loader`.
- Chaque projet et chaque version indiquent leurs loaders.
- Pour la mise à jour d'un serveur, seules les versions de son loader sont
  proposées.

### Interface

- L'assistant parle de packs Fabric, NeoForge ou Forge. Le résumé donne le
  loader du pack. Pour NeoForge et Forge, « Suivant » attend le Java du
  serveur.
- La carte Modpack de l'onglet Mods apparaît sur les serveurs NeoForge et
  Forge. Le plan de mise à jour annonce la nouvelle version du loader et la
  relance de l'installateur.

### Essai réel

Les deux packs ont été installés et lancés sans accepter l'EULA :

- « Server Optimization » sur NeoForge 21.1.181 (Minecraft 1.21.1) ;
- « The Aether Official Server Modpack » sur Forge 47.1.0 (Minecraft 1.20.1).

Dans les deux cas, le serveur s'est arrêté sur « You need to agree to the
EULA », avec `eula=false`. Le premier pack contenait un `eula.txt` : il a
été ignoré. L'installateur de Forge, relancé en 47.4.0 sur le même dossier,
a laissé un serveur qui démarre, avec ses mods.

## Options écartées

- **Installer la version que MineControl aurait choisie** : les mods d'un
  pack sont souvent liés à une version précise du loader.
- **Accepter un changement de loader à la mise à jour** : le monde et la
  configuration des mods ne suivraient pas. C'est un nouveau serveur.
- **Nettoyer `libraries/` après une mise à jour** : savoir ce qui ne sert
  plus demanderait de lire les fichiers de l'installateur. C'est peu de
  place, contre un risque de casser le serveur.

## Conséquences

- Les modpacks NeoForge et Forge, les plus nombreux sur Modrinth, peuvent
  créer un serveur et se mettre à jour.
- Une version de NeoForge ou de Forge que MineControl ne choisirait pas peut
  être installée, parce que le pack l'a demandée et qu'elle est vérifiée.
- Forge avant 1.13 reste à faire.
