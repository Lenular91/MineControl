# 0022 – Design system de l'interface

- **Statut** : acceptée, implémentée (phase 2) — 2026-12-06
- **Précise** : la partie « Design » de l'[architecture](../ARCHITECTURE.md)
  posée en phase 1
- **Remplacée en partie par** : [ADR 0036](0036-logos.md) (les blocs
  `Block`, `ServerBlock` et `--block-*` laissent place aux logos) et
  [ADR 0057](0057-theme-hanami.md) (couleurs, lueur et titres)

## Contexte

L'interface a grandi page après page pendant les phases 3 à 14. Il en
restait des écarts :

- couleurs prises hors du thème (`amber-500`, `bg-black`) et en-têtes de
  page refaits à chaque page ;
- confirmations destructrices affichées en encadrés dans la page ;
- aucun retour pour ce qui se termine en arrière-plan (un serveur prêt) ;
- navigation sans libellés et onglets coupés sur un téléphone ;
- contrastes jamais mesurés.

Choix validés au questionnaire : harmonisation, accessibilité, mobile et
retours d'action ; une identité un peu plus marquée ; une vitrine en
développement ; une validation par captures avant/après à chaque étape.

## Décision

### Jetons et composants communs

- Toutes les couleurs viennent des variables de `src/index.css`. Les
  couleurs d'état (`success`, `warning`, `destructive`) ne servent qu'aux
  états, jamais à une série de graphique ; `src/lib/tones.ts` donne pour
  chaque ton sa surface, sa couleur de texte et son icône. La couleur n'est
  jamais seule : une icône ou un libellé l'accompagne.
- Jetons ajoutés :
  - `--console` : fond de la console, plus sombre que les cartes ;
  - `--block-vanilla`, `--block-paper`, `--block-brand` : couleur du bloc
    d'un serveur selon son logiciel, toujours à côté du nom du logiciel ;
  - `--primary-strong` : violet plein sous un texte (boutons, badges).
    `--primary` reste pour le texte violet, les liens et le focus ;
  - `--input-border` : contour des champs. `--input` reste pour les fonds.
- Composants communs : `PageHeader` (un seul `h1` par page, retour,
  badge, actions), `Notice` (message dans un ton), `ConfirmDialog`,
  `Toaster`, `Block` et `ServerBlock`.

### Identité

- Un bloc isométrique en SVG : la marque (violet) et l'icône de chaque
  serveur (une couleur par logiciel).
- Ce qui tourne est mis en avant : un halo violet autour de la carte d'un
  serveur en marche et de son bloc, et un point vert qui pulse lentement.
- Titres de page plus grands et plus gras ; une seule lueur violette très
  légère en haut de la page. Le reste reste sobre.

### Notifications

- Radix Toast (déjà dans `radix-ui`), en bas à droite, 6 s, au plus 3 à
  la fois. Lues par les lecteurs d'écran ; F8 y amène le focus.
- Seulement pour ce qu'on manquerait sans elles :
  - un serveur prêt, arrêté, ou arrêté sans qu'on le demande, détecté
    en comparant deux lectures successives de `/servers` (états réels
    seulement, rien au premier chargement) ;
  - un serveur supprimé, dont la page se ferme.
- Les erreurs restent là où elles se produisent ; une notification n'est
  jamais le seul endroit où une erreur est montrée.

### Confirmations destructrices

- Toutes passent par `ConfirmDialog` (Radix AlertDialog) : suppression
  d'un serveur, d'un dossier, d'un fichier, d'une sauvegarde, d'un plugin
  ou d'un Java, restauration, arrêt forcé, remplacement d'un fichier,
  expulsion et bannissements.
- Taper le nom reste obligatoire là où il l'était (`ConfirmByName`) :
  serveur, dossier, restauration, arrêt forcé.
- Un clic à côté ne ferme pas ; Échap et « Annuler » ferment, sauf pendant
  l'envoi. Le focus va au champ, sinon à « Annuler » : Entrée seule ne
  détruit rien. Il revient ensuite à ce qui l'avait.
- L'erreur d'un essai s'affiche dans la boîte : la page derrière est
  couverte.

### Mobile (375 px)

- Navigation dans un tiroir avec ses libellés (Radix Dialog), fermé après
  un choix.
- Page d'un serveur : l'état et les actions d'abord, puis les mesures
  (deux tuiles par ligne), puis les onglets, qui passent à la ligne.
- Aucun élément ne dépasse la largeur de l'écran : vérifié sur toutes les
  pages, et par un test Playwright sur le tableau de bord et la page d'un
  serveur.

### Accessibilité

- Contrastes calculés, pas estimés : `npm run check:contrast`
  (`frontend/scripts/check-contrast.mjs`) convertit les couleurs oklch du
  thème et calcule le rapport WCAG de chaque couple listé dans
  `contrast-pairs.json`, opacités comprises. Seuils : 4,5:1 pour le texte,
  3:1 pour le contour d'un champ et l'anneau de focus. La CI le lance.
- Corrigés par ce calcul : texte des boutons violets (3,7 → 5,0), contour
  des champs (1,4 → 3,2), anneau de focus (2,1 → 4,6), rouge d'erreur dans
  un encadré (4,4 → 4,9), une clé de réglage estompée (3,9 → 6,8).
- Clavier : lien « Aller au contenu » en premier, contour de focus visible
  sur tout ce qui n'a pas d'anneau propre. Tout ce qui se clique est un vrai
  bouton ou un vrai lien.
- Aucun raccourci global : les seules touches gérées le sont dans leur
  champ (↑/↓ de la console, Entrée des réglages), donc rien n'agit pendant
  une saisie ailleurs.
- Si le système demande de réduire les animations, rien ne tourne, ne
  pulse ni ne glisse (règle globale dans `index.css`) ; les animations
  ajoutées sont en plus sous `motion-safe`.

### Vitrine

- `/design`, en développement seulement (absente de la compilation de
  production, vérifié par un test) : couleurs, typographie, blocs, boutons,
  états des serveurs, cartes, messages, notifications, confirmations,
  formulaires, onglets.

## Options écartées

- **Une bibliothèque de notifications** (sonner…) : Radix Toast est déjà
  installé avec `radix-ui`.
- **Des notifications pour les erreurs** : elles disparaissent ; l'erreur
  doit rester à côté de ce qui a échoué.
- **Assombrir `--primary` pour tout** : les liens violets passeraient sous
  4,5:1. D'où deux violets, un pour le texte et un sous le texte.
- **Monter `--input` à 35 %** : les fonds des boutons et de l'onglet actif
  s'éclairciraient. D'où un jeton réservé au contour des champs.
- **Une liste déroulante pour les onglets sur mobile** : elle cache les
  sections ; sur deux ou trois lignes, toutes restent visibles.
- **Un outil d'audit automatique** (axe…) : une dépendance de plus ; le
  calcul des contrastes et les tests au clavier couvrent les règles
  choisies.

## Conséquences

- Une nouvelle couleur s'ajoute dans `index.css`, puis dans
  `contrast-pairs.json` avec ses fonds, avant d'être utilisée.
- Une nouvelle action destructrice passe par `ConfirmDialog` ; une nouvelle
  action qui se termine en arrière-plan peut appeler `notify`.
- Les contrastes calculés ne couvrent que les couples listés : un nouveau
  couple doit y être ajouté.
