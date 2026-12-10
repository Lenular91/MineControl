# Dépôt propre et release 1.0.0

## Intention

Le dépôt GitHub doit avoir l'air d'un projet professionnel : un README clair
qui donne envie et explique vite, une licence, un historique des versions, et
une vraie release téléchargeable. L'installateur publié est périmé (0.1.0 du
8 décembre, sans les phases 26 à 33).

## Objectifs

- README en anglais (`README.md`) et en français (`README.fr.md`), liés
  entre eux : logo et accroche, badges (CI, licence, version, Windows 11),
  3-4 captures d'écran, fonctionnalités par thème, installation et premier
  serveur, jouer avec des amis et accès à distance, sécurité (local par
  défaut, CLUF jamais accepté à la place de l'utilisateur), développement,
  documentation, licence.
- Le guide d'utilisation détaillé du README actuel (amis, statistiques,
  datapacks, serveur optimisé, pré-génération, identité, changer de PC,
  mods) passe dans `docs/GUIDE.md` (français), à jour.
- `LICENSE` MIT, « Copyright (c) 2026 Lenular91 ».
- `CHANGELOG.md` (format Keep a Changelog) : 1.0.0 résume les 33 phases.
- `CONTRIBUTING.md` court ; modèles d'issues GitHub (bug, idée).
- Version 1.0.0 (semver) dans `backend/pyproject.toml` et
  `frontend/package.json` ; ADR sur la politique de version.
- Installateur reconstruit et vérifié (installation dans un dossier de test,
  lancement, désinstallation).
- Release GitHub `v1.0.0` : installateur, son SHA-256, notes tirées du
  CHANGELOG ; montrée à l'utilisateur avant publication.

## Non-objectifs

- Signature de l'installateur (certificat payant).
- Mises à jour automatiques (refusées).
- Traduction de l'application.

## Anti-objectifs

- Captures avec des données inventées ou les vrais serveurs de
  l'utilisateur.
- Logo Minecraft/Mojang, bloc d'herbe ou police de Minecraft dans le README.
- Adresse e-mail de l'utilisateur dans un fichier publié.
- Publier la release ou pousser le tag sans l'accord de l'utilisateur.

## Approches

- **Captures — A. MineControl de test isolé avec un vrai petit serveur**
  (choisie) : données réelles ; CLUF accepté pour ce seul serveur de test
  (accord donné), tout supprimé ensuite. B. Pages simulées : écartée, elles
  montreraient de fausses statistiques.
- **Publication — A. `gh` installé, connexion faite par l'utilisateur**
  (choisie). B. Publication à la main sur github.com : écartée par
  l'utilisateur.

## Décisions

- Captures dans `docs/images/` (PNG, largeur raisonnable).
- La version affichée par l'application vient déjà du backend.
- Le tag `v1.0.0` pointe sur le commit de fusion dans `main`.
- Travail sur la branche `release/1.0.0`, fusion sur demande seulement.

## Laissé au constructeur

- Écrans choisis pour les captures, ordre et textes des sections.
- Contenu exact des modèles d'issues et de CONTRIBUTING.
