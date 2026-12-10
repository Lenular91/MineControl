# Logos de MineControl et des logiciels de serveur (phase 29) — conception

- **Date** : 2026-12-10
- **Taille** : petit changement (conception courte)

## Intention

Les icônes actuelles, des cubes de couleur, ne plaisent pas à l'utilisateur.
Il veut des icônes plus belles et plus professionnelles : les logos officiels
des logiciels de serveur quand c'est possible, et un vrai logo pour
MineControl.

## Objectifs

- Chaque serveur montre le logo de son logiciel : logos officiels pour Paper,
  Fabric, NeoForge et Forge ; icône maison pour Vanilla.
- Nouveau logo de MineControl partout : menu, page de connexion à distance,
  onglet du navigateur, fenêtre, icône de notification et installateur.

## Non-objectifs et anti-objectifs

- Pas de logo de Minecraft ni de bloc d'herbe : ils appartiennent à Mojang,
  qui en interdit l'usage dans d'autres applications.
- Ne jamais modifier un logo officiel (couleurs, proportions, ajouts) : la
  charte de PaperMC l'interdit, et on applique la même règle aux autres.
- Pas de chargement des logos depuis Internet : l'application doit marcher
  hors ligne et ne contacter personne pour afficher une icône.

## Approches

- **Fichiers rangés dans l'application** (choisie) : les logos officiels sont
  copiés dans `frontend/public/logos/`, avec leur source et leur licence.
- **Chargés depuis les sites officiels** : écartée (hors ligne, requêtes vers
  des tiers à chaque affichage).
- **Série d'icônes maison dans un même style** : écartée par l'utilisateur,
  qui préfère les vrais logos.

## Décisions

### Logos officiels (choix de l'utilisateur)

| Logiciel | Fichier source | Conditions |
|---|---|---|
| Paper | `https://assets.papermc.io/brand/papermc_logo.min.svg` | charte PaperMC : usage permis « pour représenter Paper dans les sélecteurs de serveurs et endroits similaires » ; pas de recoloration, déformation ni modification |
| Fabric | `https://github.com/FabricMC/community/raw/main/media/unascribed/png/fabric.png` | CC0 (créé par unascribed) |
| NeoForge | `https://github.com/neoforged/NeoForge/raw/26.4.x/docs/assets/neoforged_logo.png` | dépôt sous LGPL 2.1, pas de règle propre au logo |
| Forge | `https://github.com/MinecraftForge/MinecraftForge/raw/26.3/docs/assets/Forge_logo.svg` | dépôt sous LGPL 2.1, pas de règle propre au logo |

- Un fichier `frontend/public/logos/README.md` note pour chacun la source, la
  licence ou la charte, et la date de copie.
- Affichage : sur une tuile carrée arrondie anthracite, logo centré, mis à
  l'échelle sans déformation (proportions gardées), jamais recoloré.
- Serveur lancé : halo violet autour de la tuile (le logo lui-même n'est pas
  touché), à la place du cube qui s'éclairait.
- Les icônes restent décoratives (`aria-hidden`) : le nom du logiciel est
  écrit à côté.

### Logo de MineControl : version « E » (choix de l'utilisateur)

Un « M » en pixels violets en relief, dans le contour hexagonal d'un bloc vu
de biais, sur une tuile anthracite :

```svg
<svg viewBox="0 0 32 32">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#23202c"/><stop offset="1" stop-color="#121116"/></linearGradient>
    <linearGradient id="vi" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c4b5fd"/><stop offset="1" stop-color="#7c3aed"/></linearGradient>
    <linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#c4b5fd"/><stop offset="1" stop-color="#6d28d9"/></linearGradient>
  </defs>
  <rect width="32" height="32" rx="8" fill="url(#bg)"/>
  <path d="M16 2.8 27.5 9.4v13.2L16 29.2 4.5 22.6V9.4Z" fill="none" stroke="url(#ring)" stroke-width="1.8" stroke-linejoin="round"/>
  <g transform="translate(16 16) scale(.72) translate(-16 -16)">
    <g fill="url(#vi)">
      <rect x="6" y="8" width="4" height="16" rx=".6"/><rect x="22" y="8" width="4" height="16" rx=".6"/>
      <rect x="10" y="10" width="4" height="4" rx=".6"/><rect x="18" y="10" width="4" height="4" rx=".6"/>
      <rect x="14" y="14" width="4" height="4" rx=".6"/>
    </g>
    <g fill="#fff" opacity=".35">
      <rect x="6.6" y="8.5" width="2.8" height=".8"/><rect x="22.6" y="8.5" width="2.8" height=".8"/>
      <rect x="10.6" y="10.5" width="2.8" height=".8"/><rect x="18.6" y="10.5" width="2.8" height=".8"/>
      <rect x="14.6" y="14.5" width="2.8" height=".8"/>
    </g>
  </g>
</svg>
```

- Remplace le cube dans le menu et sur la page de connexion à distance, et le
  « M » de `frontend/public/favicon.svg`.
- `backend/src/minecontrol/desktop/MineControl.png` (256 px) et
  `MineControl.ico` (16 à 256 px) sont régénérés depuis ce SVG : fenêtre,
  icône de notification, raccourcis et installateur.
- Le trait de l'hexagone peut être un peu épaissi aux petites tailles (16 px)
  pour rester lisible : choix laissé au constructeur.

### Icône de Vanilla : version « E » (choix de l'utilisateur)

Une jeune pousse dessinée en pixels, sur une tuile vert très sombre, dans le
même esprit que le « M » du logo :

```svg
<svg viewBox="0 0 32 32">
  <defs><linearGradient id="gbg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1f2b22"/><stop offset="1" stop-color="#111814"/></linearGradient></defs>
  <rect width="32" height="32" rx="8" fill="url(#gbg)"/>
  <rect x="15" y="13" width="2" height="12" fill="#a16207"/>
  <g fill="#4ade80"><rect x="7" y="9" width="3" height="3"/><rect x="10" y="11" width="3" height="3"/><rect x="13" y="13" width="2" height="2"/></g>
  <g fill="#22c55e"><rect x="22" y="7" width="3" height="3"/><rect x="19" y="9" width="3" height="3"/><rect x="17" y="11" width="2" height="2"/></g>
  <g fill="#86efac"><rect x="10" y="8" width="3" height="3"/><rect x="19" y="6" width="3" height="3"/></g>
  <rect x="9" y="25" width="14" height="2" rx=".5" fill="#713f12"/>
</svg>
```

### Composants (choix de Claude)

- `components/brand/MineControlLogo.tsx` remplace l'usage « marque » de
  `Block`. `features/servers/ServerBlock.tsx` devient `ServerLogo` (logo du
  logiciel, halo si lancé). `Block` et les couleurs `--block-*` qui ne
  servent plus sont retirés. La page Design montre la nouvelle série.
- Les identifiants des dégradés SVG sont uniques par instance (`useId`), sinon
  plusieurs logos sur une même page se mélangent.

## Laissé au constructeur

- Comment rendre le SVG en PNG pour l'icône Windows (par exemple avec le
  Chromium de Playwright déjà installé, puis Pillow pour le `.ico`).
- Le détail des tests e2e (chaque logiciel affiche son logo, halo si lancé,
  favicon présent).
