# 0036 – Logos de MineControl et des serveurs

- **Statut** : acceptée, implémentée (phase 29) — 2026-12-10
- **Précisée par** : [ADR 0040](0040-identite-du-serveur.md) (icône choisie par l'utilisateur)
- **Remplacée en partie par** : [ADR 0057](0057-theme-hanami.md) (logo de
  MineControl et lueur d'un serveur en marche)
- **Conception** : [logos](../superpowers/specs/2026-12-10-logos-design.md)

## Contexte

Les serveurs et MineControl étaient représentés par de simples cubes de
couleur (`Block`, `ServerBlock`), peu lisibles et peu soignés.

## Approches considérées

- **Logos officiels des logiciels et icône maison pour Vanilla** (choisie) :
  le logiciel se reconnaît d'un coup d'œil ; Vanilla n'a pas de logo
  utilisable (ceux de Minecraft et de Mojang sont exclus).
- **Icônes maison pour tous** : écartée par l'utilisateur.
- **Garder les cubes en les retouchant** : écartée, le problème venait des
  cubes eux-mêmes.

## Décision

- **MineControl** (`components/brand/MineControlLogo.tsx`) : un « M » en
  pixels dans le contour d'un bloc hexagonal, violet, sans fond. Même
  dessin pour `public/favicon.svg`, l'icône de la barre des tâches
  (`desktop/MineControl.png`, rendue par `npm run icon:app`) et
  `MineControl.ico` (16 à 256 px).
- **Vanilla** (`components/brand/VanillaLogo.tsx`) : une pousse en pixels,
  maison ; ni logo Minecraft ni bloc d'herbe.
- **Paper, Fabric, NeoForge, Forge** (`features/servers/ServerLogo.tsx`) :
  fichiers officiels livrés avec l'application dans `public/logos/` (rien
  n'est chargé depuis Internet), sources et conditions dans
  `public/logos/README.md`. NeoForge et Forge : l'avatar carré de leur
  organisation GitHub, leurs logos texte étant illisibles en carré.
- Les logos officiels ne sont jamais modifiés : pas de recoloration ni de
  déformation (`object-contain`), posés sur une tuile sombre.
- Un serveur en marche garde son halo violet autour de la tuile.
- Les icônes sont décoratives (`aria-hidden`, `alt=""`) : le nom du
  logiciel est toujours écrit à côté. Chaque dégradé SVG a un identifiant
  unique par instance (`useSvgId`).
- `Block`, `ServerBlock` et les variables `--block-*` sont retirés.

## Conséquences

- Un nouveau logiciel demande un fichier dans `public/logos/`, sa source
  dans le README et une ligne dans `ServerLogo`.
- Changer le logo de MineControl : modifier le composant et
  `favicon.svg`, puis `npm run icon:app` et régénérer le `.ico`.
